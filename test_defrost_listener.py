import importlib
import subprocess
import queue
import tempfile
import threading
from contextlib import ExitStack
from alert_settings import save_alert_settings, SettingsError
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch
from airplay_activity import read_activity, write_activity

import paho.mqtt.client  # Load package metadata before the narrow Path config mocks.


with patch.object(Path, "exists", return_value=True), patch.object(
    Path, "open", mock_open(read_data="{}")
):
    defrost_listener = importlib.import_module("defrost_listener")


class GainedPlaybackTests(unittest.TestCase):
    def test_gain_renders_explicit_pcm_rate_before_playback(self):
        completed = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(defrost_listener.subprocess, "run", side_effect=[completed, completed]) as run:
            self.assertTrue(defrost_listener.play_clip_with_gain(Path("alert.mp3"), 3))

        decoder_command = run.call_args_list[0].args[0]
        player_command = run.call_args_list[1].args[0]
        self.assertEqual(decoder_command[decoder_command.index("-ar") + 1], "48000")
        self.assertEqual(decoder_command[decoder_command.index("-c:a") + 1], "pcm_s16le")
        self.assertEqual(player_command[-1], decoder_command[-1])

    def test_failed_gain_render_falls_back_before_playback_starts(self):
        failed = subprocess.CompletedProcess([], 1, "", "decode failed")
        with patch.object(defrost_listener.subprocess, "run", return_value=failed) as run:
            self.assertFalse(defrost_listener.play_clip_with_gain(Path("alert.mp3"), 3))
        run.assert_called_once()


class RuntimeDependencyTests(unittest.TestCase):
    def test_missing_required_programs_report_install_command(self):
        installed = {"aplay", "ffmpeg"}
        with patch.object(
            defrost_listener.shutil,
            "which",
            side_effect=lambda command: f"/usr/bin/{command}" if command in installed else None,
        ), self.assertLogs(level="CRITICAL") as logs:
            self.assertFalse(defrost_listener.check_runtime_dependencies())

        message = "\n".join(logs.output)
        self.assertIn("amixer, mpg123", message)
        self.assertIn("sudo apt install alsa-utils mpg123", message)

    def test_missing_optional_ffmpeg_warns_without_failing_startup(self):
        with patch.object(
            defrost_listener.shutil,
            "which",
            side_effect=lambda command: None if command == "ffmpeg" else f"/usr/bin/{command}",
        ), self.assertLogs(level="WARNING") as logs:
            self.assertTrue(defrost_listener.check_runtime_dependencies())

        self.assertIn("sudo apt install ffmpeg", "\n".join(logs.output))


class AlertQueueTests(unittest.TestCase):
    def setUp(self):
        self.resources = ExitStack()
        self.addCleanup(self.resources.close)
        directory = self.resources.enter_context(tempfile.TemporaryDirectory())
        self.settings_path = Path(directory) / "settings.json"
        self.airplay_path = Path(directory) / "airplay.state"
        self.queue = queue.Queue()
        for name, value in (("play_queue", self.queue), ("ALERTS_SETTINGS_PATH", self.settings_path),
                            ("STATE_PATH", self.airplay_path)):
            self.resources.enter_context(patch.object(defrost_listener, name, value))
        self.activity = self.resources.enter_context(patch.object(defrost_listener, "record_activity"))
        self.history = self.resources.enter_context(patch.object(defrost_listener, "record_payload"))
        self.resources.enter_context(patch.object(defrost_listener, "resolve_clip_path", side_effect=lambda name: Path(name)))
        self.volume = self.resources.enter_context(patch.object(defrost_listener, "set_volume"))
        self.play = self.resources.enter_context(patch.object(defrost_listener, "play_clip"))

    def enqueue(self, name):
        defrost_listener.handle_message(name.encode())

    def drain(self):
        self.queue.put(None)
        defrost_listener.playback_worker()
        self.assertEqual(self.queue.unfinished_tasks, 0)

    def test_existing_payloads_keep_fifo_volume_and_gain(self):
        for payload in ('first.wav', '"second.mp3"', '{"clip":"third.wav","volume":25,"gain_db":3}'):
            self.enqueue(payload)
        self.drain()
        self.assertEqual([call.args[0].name for call in self.play.call_args_list], ["first.wav", "second.mp3", "third.wav"])
        self.assertEqual(self.play.call_args_list[-1].args, (Path("third.wav"), 3, 25))
        self.assertEqual(self.volume.call_args_list[-1].args, (25,))

    def test_disabled_incoming_request_is_skipped_but_recorded(self):
        save_alert_settings(self.settings_path, False)
        self.enqueue("skip.wav")
        self.assertTrue(self.queue.empty())
        self.history.assert_called_once()
        self.activity.assert_called_with("skipped alert", "skip.wav")

    def test_off_on_invalidates_backlog_and_accepts_only_new_requests(self):
        self.enqueue("old.wav")
        save_alert_settings(self.settings_path, False)
        save_alert_settings(self.settings_path, True)
        self.enqueue("new.wav")
        self.drain()
        self.play.assert_called_once_with(Path("new.wav"), 0, 80, token="")

    def test_airplay_dismisses_incoming_and_invalidates_pending_even_after_stop(self):
        self.enqueue("old.wav")
        write_activity(self.airplay_path, True)
        self.enqueue("during.wav")
        write_activity(self.airplay_path, False)
        self.enqueue("after.wav")
        self.drain()
        self.assertEqual([call.args[0].name for call in self.play.call_args_list], ["after.wav"])
        self.activity.assert_any_call("skipped alert", "during.wav")
        self.activity.assert_any_call("skipped alert", "old.wav")

    def test_airplay_start_during_dispatch_records_dismissal(self):
        self.enqueue("interrupted.wav")
        self.play.side_effect = defrost_listener.AirPlayStarted
        self.drain()
        self.activity.assert_called_with("skipped alert", "interrupted.wav")

    def test_airplay_stop_repairs_corrupt_state_without_replaying_queued_alerts(self):
        write_activity(self.airplay_path, False)
        self.enqueue("old.wav")
        self.airplay_path.write_text("corrupt")
        with self.assertLogs(level="ERROR"):
            self.enqueue("during.wav")
        write_activity(self.airplay_path, False)
        self.assertFalse(read_activity(self.airplay_path)[0])
        self.enqueue("new.wav")
        self.drain()
        self.assertEqual([call.args[0].name for call in self.play.call_args_list], ["new.wav"])

    def test_running_player_is_terminated_when_airplay_starts(self):
        import sys
        from unittest.mock import MagicMock

        child = MagicMock()
        child.__enter__.return_value = child
        child.communicate.side_effect = [subprocess.TimeoutExpired("player", 0.05), ("", "")]
        with patch.object(defrost_listener, "music_token", side_effect=["idle", None]), patch.object(
            defrost_listener.subprocess, "Popen", return_value=child
        ):
            with self.assertRaises(defrost_listener.AirPlayStarted):
                defrost_listener.run_interruptible_alert_command([sys.executable], "idle")
        child.terminate.assert_called_once()

    def test_off_while_clip_plays_finishes_current_and_discards_pending(self):
        started, finish = threading.Event(), threading.Event()
        completed = []
        def player(path, gain, volume, *, token):
            started.set()
            if not finish.wait(3):
                raise RuntimeError("test playback did not finish")
            completed.append(path.name)
        self.play.side_effect = player
        self.enqueue("current.wav")
        self.enqueue("pending.wav")
        worker = threading.Thread(target=defrost_listener.playback_worker)
        worker.start()
        try:
            self.assertTrue(started.wait(3))
            save_alert_settings(self.settings_path, False)
        finally:
            finish.set()
            self.queue.put(None)
            worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(completed, ["current.wav"])
        self.assertEqual(self.queue.unfinished_tasks, 0)

    def test_player_exception_does_not_kill_worker_or_strand_queue(self):
        self.enqueue("broken.wav")
        self.enqueue("next.wav")
        self.play.side_effect = [RuntimeError("failed"), None]
        with self.assertLogs(level="ERROR"):
            self.drain()
        self.assertEqual(self.play.call_count, 2)

    def test_settings_error_suppresses_playback_then_recovers(self):
        self.enqueue("old.wav")
        with patch.object(defrost_listener, "load_alert_settings", side_effect=SettingsError("unreadable")), self.assertLogs(level="ERROR"):
            self.enqueue("rejected.wav")
            self.drain()
        self.play.assert_not_called()
        self.enqueue("recovered.wav")
        self.drain()
        self.play.assert_called_once()

    def test_pulse_worker_does_not_change_hardware_volume(self):
        self.enqueue("notice.wav")
        with patch.object(defrost_listener, "AUDIO_BACKEND", "pulse"):
            self.drain()
        self.volume.assert_not_called()
        self.play.assert_called_once()

    def test_disable_during_volume_setup_cancels_undispatched_clip(self):
        self.enqueue("pending.wav")
        self.volume.side_effect = lambda value: save_alert_settings(self.settings_path, False)
        self.drain()
        self.play.assert_not_called()

    def test_disable_during_activity_write_cancels_undispatched_clip(self):
        self.enqueue("pending.wav")
        def record(event, clip):
            if event == "playing":
                save_alert_settings(self.settings_path, False)
        self.activity.side_effect = record
        self.drain()
        self.play.assert_not_called()


class PulsePlaybackTests(unittest.TestCase):
    def setUp(self):
        backend = patch.object(defrost_listener, "AUDIO_BACKEND", "pulse")
        backend.start()
        self.addCleanup(backend.stop)

    def test_wav_uses_selected_sink_and_per_stream_volume(self):
        with patch.object(defrost_listener, "PULSE_SINK", "analog"), patch.object(defrost_listener.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
            defrost_listener.play_clip(Path("alert.wav"), volume=25)
        self.assertEqual(run.call_args.args[0], ["paplay", "--volume=16384", "--stream-name=Defrost alert", "--device", "analog", "alert.wav"])

    def test_mp3_forces_pulse_and_scales_only_the_clip(self):
        with patch.object(defrost_listener, "PULSE_SINK", "analog"), patch.object(defrost_listener.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
            defrost_listener.play_clip(Path("alert.mp3"), volume=50)
        self.assertEqual(run.call_args.args[0], ["mpg123", "-q", "-o", "pulse", "-f", "16384", "-a", "analog", "alert.mp3"])

    def test_gained_clip_uses_paplay_with_requested_volume(self):
        success = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(defrost_listener.subprocess, "run", return_value=success) as run:
            defrost_listener.play_clip(Path("alert.mp3"), 3, 50)
        self.assertEqual(run.call_args_list[0].args[0][0], "ffmpeg")
        self.assertEqual(run.call_args_list[1].args[0][:2], ["paplay", "--volume=32768"])

    def test_pulse_dependencies_do_not_require_alsa(self):
        with patch.object(defrost_listener.shutil, "which", side_effect=lambda name: None if name in ("amixer", "aplay") else name):
            self.assertTrue(defrost_listener.check_runtime_dependencies())

    def test_invalid_backend_fails_startup(self):
        with patch.object(defrost_listener, "AUDIO_BACKEND", "typo"), self.assertLogs(level="CRITICAL"):
            self.assertFalse(defrost_listener.check_runtime_dependencies())

    def test_legacy_alsa_commands_remain_unchanged(self):
        success = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(defrost_listener, "AUDIO_BACKEND", "alsa"), patch.object(defrost_listener, "ALSA_DEVICE", "defrost"), patch.object(defrost_listener.subprocess, "run", return_value=success) as run:
            defrost_listener.play_clip(Path("alert.wav"))
            defrost_listener.play_clip(Path("alert.mp3"))
        self.assertEqual(run.call_args_list[0].args[0], ["aplay", "-q", "-D", "defrost", "alert.wav"])
        self.assertEqual(run.call_args_list[1].args[0], ["mpg123", "-q", "-a", "defrost", "alert.mp3"])


if __name__ == "__main__":
    unittest.main()
