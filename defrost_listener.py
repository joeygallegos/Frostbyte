#!/usr/bin/env python3
import json
import logging
import math
import os
import queue
import shutil
import subprocess
import tempfile
import threading
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import paho.mqtt.client as mqtt

from payload_history import record_payload
from alert_settings import SettingsError, load_alert_settings
from airplay_activity import STATE_PATH, alert_command_lock, read_activity

# === Load config.json ===
CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

if not CONFIG_PATH.exists():
    raise FileNotFoundError(f"Missing config.json at: {CONFIG_PATH}")

with CONFIG_PATH.open() as f:
    CONFIG = json.load(f)

MQTT_HOST = CONFIG.get("mqtt_host", "localhost")
MQTT_PORT = CONFIG.get("mqtt_port", 1883)
MQTT_TOPIC = CONFIG.get("mqtt_topic", "home/ambient-audio")
CLIENT_ID = CONFIG.get("client_id", "frostbyte-defrost-listener")

AUDIO_DIR = Path(CONFIG.get("audio_dir", str(Path(__file__).resolve().parent)))
ALLOWED_EXTS = set(CONFIG.get("allowed_exts", [".wav", ".mp3"]))
ACTIVITY_LOG_PATH = Path(CONFIG.get("activity_log_path", str(Path(__file__).resolve().parent / "playback_activity.jsonl")))
PAYLOAD_HISTORY_PATH = Path(CONFIG.get("payload_history_path", str(Path(__file__).resolve().parent / "payload_history.json")))
ACTIVITY_LOG_LIMIT = 200
ACTIVITY_LOG_MAX_READ_BYTES = 256 * 1024

ALERTS_SETTINGS_PATH = Path(CONFIG.get("alerts_settings_path", str(Path(__file__).resolve().parent / "alerts_settings.json"))).expanduser()
if not ALERTS_SETTINGS_PATH.is_absolute():
    ALERTS_SETTINGS_PATH = Path(__file__).resolve().parent / ALERTS_SETTINGS_PATH
AUDIO_BACKEND = CONFIG.get("audio_backend", "alsa")
PULSE_SINK = CONFIG.get("pulse_sink", "")

ALSA_DEVICE = CONFIG.get("alsa_device", "default")
VOLUME_CONTROL = CONFIG.get("volume_control", "PCM")

LOG_LEVEL = CONFIG.get("log_level", "INFO").upper()
DEFAULT_VOLUME = CONFIG.get("default_volume", 80)  # 0-100
DEFAULT_GAIN_DB = CONFIG.get("default_gain_db", 0)
MAX_GAIN_DB = CONFIG.get("max_gain_db", 12)
CLIP_GAINS_DB = CONFIG.get("clip_gains_db", {})

MIN_GAIN_DB = -60

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

play_queue: "queue.Queue[dict]" = queue.Queue()
activity_log_lock = threading.Lock()


def check_runtime_dependencies() -> bool:
    """Report missing playback programs before accepting MQTT messages."""
    if AUDIO_BACKEND not in ("alsa", "pulse"):
        logging.critical("audio_backend must be 'alsa' or 'pulse'.")
        return False
    required_commands = (
        {"paplay": "pulseaudio-utils"} if AUDIO_BACKEND == "pulse"
        else {"amixer": "alsa-utils", "aplay": "alsa-utils"}
    )
    if ".mp3" in ALLOWED_EXTS:
        required_commands["mpg123"] = "mpg123"

    missing_commands = sorted(command for command in required_commands if shutil.which(command) is None)
    if missing_commands:
        # Include package names in the startup error so a systemd-only operator
        # can repair the host directly from journalctl without consulting docs.
        missing_packages = sorted({required_commands[command] for command in missing_commands})
        logging.critical(
            "Missing required system programs: %s. On Debian/Raspberry Pi OS, install them with: sudo apt install %s",
            ", ".join(missing_commands),
            " ".join(missing_packages),
        )
        return False

    # FFmpeg is needed only when a payload or configuration requests digital
    # gain. Preserve the existing ungained-playback fallback when it is absent.
    if shutil.which("ffmpeg") is None:
        logging.warning(
            "FFmpeg is not installed; digital gain is unavailable. "
            "On Debian/Raspberry Pi OS, install it with: sudo apt install ffmpeg"
        )

    return True


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def number_setting(value, default: float, name: str) -> float:
    """Return a finite numeric setting, or its default when invalid."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        logging.warning("Invalid %s %r; using %s", name, value, default)
        return float(default)

    if not math.isfinite(number):
        logging.warning("Invalid %s %r; using %s", name, value, default)
        return float(default)

    return number


def set_volume(percent):
    """Set ALSA output volume (0-100)."""
    percent = round(clamp(number_setting(percent, 80, "volume"), 0, 100))
    subprocess.run(
        ["amixer", "sset", VOLUME_CONTROL, f"{percent}%"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def sanitize_clip_name(clip: str) -> str:
    return os.path.basename(clip.strip())


def resolve_clip_path(clip_name: str) -> Optional[Path]:
    clip_name = sanitize_clip_name(clip_name)
    clip_path = AUDIO_DIR / clip_name

    if not clip_path.exists():
        logging.warning("Requested clip does not exist: %s", clip_name)
        return None

    if clip_path.suffix.lower() not in ALLOWED_EXTS:
        logging.warning("Unsupported extension for: %s", clip_name)
        return None

    return clip_path


def record_activity(event: str, clip: str) -> None:
    """Persist a bounded, payload-free activity trail for the browser manager."""
    entry = {
        "time": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "clip": clip,
    }
    try:
        with activity_log_lock:
            try:
                with ACTIVITY_LOG_PATH.open("rb") as activity_log:
                    activity_log.seek(max(0, ACTIVITY_LOG_PATH.stat().st_size - ACTIVITY_LOG_MAX_READ_BYTES))
                    previous = activity_log.read().decode("utf-8", errors="replace").splitlines()
            except FileNotFoundError:
                previous = []

            # Keep only valid, complete records from the old file. This also
            # repairs a partially written file left by an unexpected shutdown.
            lines = []
            for line in previous:
                try:
                    existing = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if all(isinstance(existing.get(key), str) for key in ("time", "event", "clip")):
                    lines.append(json.dumps(existing, separators=(",", ":")))
            lines = lines[-(ACTIVITY_LOG_LIMIT - 1):]
            lines.append(json.dumps(entry, separators=(",", ":")))

            # Replace the file atomically so the web server reads either the
            # complete previous log or complete new log, never a truncated one.
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=ACTIVITY_LOG_PATH.parent, delete=False) as temporary:
                temporary.write("\n".join(lines) + "\n")
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, ACTIVITY_LOG_PATH)
    except OSError as exc:
        # Recording must never interrupt sound playback if storage is unavailable.
        logging.warning("Could not update playback activity log: %s", exc)


def wav_player_command(path: Path, volume: float) -> list[str]:
    if AUDIO_BACKEND == "pulse":
        # Set only this alert's initial stream volume; never move the shared
        # hardware/master level when music can use the same output.
        level = round(clamp(number_setting(volume, DEFAULT_VOLUME, "volume"), 0, 100) * 65536 / 100)
        command = ["paplay", f"--volume={level}", "--stream-name=Defrost alert"]
        if PULSE_SINK:
            command.extend(["--device", PULSE_SINK])
        return command + [str(path)]
    return ["aplay", "-q", "-D", ALSA_DEVICE, str(path)]


class AirPlayStarted(Exception):
    """An alert became ineligible while being prepared or played."""


def music_token():
    try:
        playing, token = read_activity(STATE_PATH)
    except (OSError, ValueError):
        logging.error("AirPlay activity unavailable; skipping alert")
        return None
    return None if playing else token


def run_alert_command(command, token):
    if token is None or STATE_PATH is None:
        return subprocess.run(command, capture_output=True, text=True)
    # Legacy hosts may run a system service without a user runtime directory.
    guard = alert_command_lock(STATE_PATH) if STATE_PATH.parent.is_dir() else nullcontext()
    with guard:
        return run_interruptible_alert_command(command, token)


def run_interruptible_alert_command(command, token):
    if token != music_token():
        raise AirPlayStarted
    # communicate drains both pipes while waiting, including on player errors.
    # Poll the session token so even a short session can interrupt this alert.
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        while True:
            try:
                stdout, stderr = child.communicate(timeout=0.05)
                return subprocess.CompletedProcess(command, child.returncode, stdout, stderr)
            except subprocess.TimeoutExpired:
                if token == music_token():
                    continue
                child.terminate()
                try:
                    child.communicate(timeout=0.25)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate()
                raise AirPlayStarted


def play_clip_with_gain(path: Path, gain_db: float, volume: float = DEFAULT_VOLUME, token=None) -> bool:
    """Render gained PCM with FFmpeg, then play through the configured backend."""
    audio_filter = f"volume={gain_db:g}dB,alimiter=limit=0.95"
    temporary_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
            temporary_path = Path(temporary.name)

        # A complete seekable WAV gives aplay an unambiguous header. Explicit
        # 48 kHz signed 16-bit PCM also keeps ALSA negotiation consistent across
        # MP3 source rates while FFmpeg resamples without changing duration.
        decoder_cmd = [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(path),
            "-af",
            audio_filter,
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            str(temporary_path),
        ]
        logging.debug("Running: %s", " ".join(decoder_cmd))
        try:
            decoder = run_alert_command(decoder_cmd, token)
        except FileNotFoundError:
            logging.warning(
                "FFmpeg is not installed; playing %s without the requested gain",
                path.name,
            )
            return False
        if decoder.returncode != 0:
            logging.error("FFmpeg stderr: %s", decoder.stderr.strip())
            return False

        player_cmd = wav_player_command(temporary_path, volume)
        logging.debug("Running: %s", " ".join(player_cmd))
        player = run_alert_command(player_cmd, token)
        if player.returncode != 0:
            raise RuntimeError(f"Audio player exited with status {player.returncode}: {player.stderr.strip()}")
        return True
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError as exc:
                logging.warning("Could not remove temporary gained audio: %s", exc)


def play_clip(path: Path, gain_db: float = 0, volume: float = DEFAULT_VOLUME, *, token=None):
    device = (PULSE_SINK or "default PulseAudio sink") if AUDIO_BACKEND == "pulse" else ALSA_DEVICE
    logging.info("Playing clip: %s on device: %s", path.name, device)

    if gain_db:
        logging.info("Applying %.1f dB digital gain", gain_db)
        try:
            if play_clip_with_gain(path, gain_db, volume, token):
                return
        except AirPlayStarted:
            raise
        except Exception as exc:
            logging.error("Error while playing with gain: %s", exc)
            return

    if path.suffix.lower() == ".wav":
        cmd = wav_player_command(path, volume)
    elif path.suffix.lower() == ".mp3":
        if AUDIO_BACKEND == "pulse":
            # mpg123's software scale affects this decoded clip only. The pulse
            # module is explicit so an unavailable server cannot fall back to ALSA.
            scale = round(clamp(number_setting(volume, DEFAULT_VOLUME, "volume"), 0, 100) * 32768 / 100)
            cmd = ["mpg123", "-q", "-o", "pulse", "-f", str(scale)]
            if PULSE_SINK:
                cmd.extend(["-a", PULSE_SINK])
            cmd.append(str(path))
        else:
            cmd = ["mpg123", "-q", "-a", ALSA_DEVICE, str(path)]
    else:
        logging.error("No handler for extension: %s", path.suffix)
        return

    logging.debug("Running: %s", " ".join(cmd))

    try:
        result = run_alert_command(cmd, token)
        if result.returncode != 0:
            logging.error("Player stderr: %s", result.stderr)
    except AirPlayStarted:
        raise
    except Exception as exc:
        logging.error("Error while playing: %s", exc)


def get_gain_db(path: Path, meta: dict) -> float:
    """Resolve message, per-clip, and default gain in descending priority."""
    configured_max = number_setting(MAX_GAIN_DB, 12, "max_gain_db")
    max_gain_db = clamp(configured_max, 0, 30)

    if "gain_db" in meta:
        raw_gain = meta["gain_db"]
    elif isinstance(CLIP_GAINS_DB, dict) and path.name in CLIP_GAINS_DB:
        raw_gain = CLIP_GAINS_DB[path.name]
    else:
        raw_gain = DEFAULT_GAIN_DB

    gain_db = number_setting(raw_gain, 0, "gain_db")
    bounded_gain_db = clamp(gain_db, MIN_GAIN_DB, max_gain_db)
    if bounded_gain_db != gain_db:
        logging.warning(
            "Gain %.1f dB is outside the allowed range; using %.1f dB",
            gain_db,
            bounded_gain_db,
        )

    return bounded_gain_db


def alert_settings():
    """Read the saved preference each time; never assume stale cached state."""
    try:
        return load_alert_settings(ALERTS_SETTINGS_PATH)
    except SettingsError as exc:
        logging.error("Alerts settings unavailable; skipping playback (%s)", type(exc).__name__)
        return None


def alert_is_eligible(item):
    settings = alert_settings()
    return (
        settings is not None
        and settings["alerts_enabled"]
        and item["generation"] == settings["generation"]
        and item["music_token"] == music_token()
    )


def playback_worker():
    logging.info("Playback worker ready.")
    while True:
        item = play_queue.get()
        try:
            if item is None:
                break
            clip_path = item["path"]
            # Generation invalidates all requests accepted before an off/on
            # transition, even when the worker was busy and never saw 'off'.
            if not alert_is_eligible(item):
                record_activity("skipped alert", clip_path.name)
                continue
            meta = item.get("meta", {})
            volume = meta.get("volume", DEFAULT_VOLUME)
            gain_db = get_gain_db(clip_path, meta)
            if AUDIO_BACKEND == "alsa":
                set_volume(volume)
            record_activity("playing", clip_path.name)
            # Volume setup and activity persistence can block. Recheck after
            # those operations so disabling during setup still cancels a clip
            # that has not yet been dispatched to the player.
            if not alert_is_eligible(item):
                record_activity("skipped alert", clip_path.name)
                continue
            play_clip(clip_path, gain_db, volume, token=item["music_token"])
            record_activity("playback attempt ended", clip_path.name)
        except AirPlayStarted:
            record_activity("skipped alert", clip_path.name)
        except Exception:
            # One bad request or failed player must not strand subsequent FIFO
            # entries or leave Queue.join() waiting for an unfinished task.
            logging.exception("Alert playback attempt failed")
        finally:
            play_queue.task_done()


def handle_message(payload_raw: bytes):
    # Capture this before writing history or validating the clip path.
    token = music_token()
    text = payload_raw.decode("utf-8", errors="replace").strip()
    logging.info(f"Received payload: {text}")

    # Cache the message before validation so ignored triggers remain visible for
    # diagnosis and can be corrected from the browser rather than disappearing.
    try:
        record_payload(PAYLOAD_HISTORY_PATH, text)
    except OSError as exc:
        # History is observability only; unavailable storage must not prevent an
        # otherwise valid request from reaching the playback queue.
        logging.warning("Could not update payload history: %s", exc)

    try:
        data = json.loads(text)
        if isinstance(data, dict):
            clip_name = data.get("clip")
            meta = data
        elif isinstance(data, str):
            clip_name = data
            meta = {}
        else:
            clip_name = None
            meta = {}
    except json.JSONDecodeError:
        clip_name = text
        meta = {}

    if not clip_name:
        logging.warning("No 'clip' in message - ignoring.")
        record_activity("ignored trigger", "(no clip)")
        return

    clip_path = resolve_clip_path(clip_name)
    if not clip_path:
        record_activity("ignored trigger", sanitize_clip_name(str(clip_name)))
        return

    settings = alert_settings()
    if token is None or settings is None or not settings["alerts_enabled"]:
        record_activity("skipped alert", clip_path.name)
        return
    record_activity("triggered", clip_path.name)
    play_queue.put({"path": clip_path, "meta": meta, "generation": settings["generation"], "music_token": token})


def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        logging.info("Connected to MQTT broker.")
        client.subscribe(MQTT_TOPIC)
        logging.info("Subscribed → %s", MQTT_TOPIC)
    else:
        logging.error(f"MQTT connection failed: reason={reason_code}")


def on_message(client, userdata, msg):
    handle_message(msg.payload)


def main():
    if not check_runtime_dependencies():
        return 1

    worker = threading.Thread(target=playback_worker, daemon=True)
    worker.start()

    client = mqtt.Client(client_id=CLIENT_ID, callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        logging.info("Shutting down.")
    finally:
        play_queue.put(None)
        worker.join()
        client.disconnect()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
