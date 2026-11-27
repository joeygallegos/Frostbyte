"""Manage the user's Shairport receiver and its dedicated name fragment."""

import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path


_lock = threading.Lock()


class AirPlaySettingsError(RuntimeError):
    """The receiver name could not be read or applied."""


def validate_name(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Enter a speaker name.")
    name = value.strip()
    # RAOP adds a device identifier to its DNS instance name. Keep the user
    # portion within Shairport's 50-byte budget, including multibyte characters.
    # Percent signs are Shairport substitutions, not literal name characters.
    if not name or not value.isprintable() or "%" in name:
        raise ValueError("Use a nonempty name without control characters or %.")
    try:
        length = len(name.encode("utf-8"))
    except UnicodeError as exc:
        raise ValueError("Enter a valid speaker name.") from exc
    if length > 50:
        raise ValueError("Speaker name is too long. Try a shorter name.")
    return name


def read_name(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8").strip()
        if not text.startswith("name = ") or not text.endswith(";"):
            raise ValueError("Invalid name fragment")
        return validate_name(json.loads(text[7:-1]))
    except (OSError, ValueError) as exc:
        raise AirPlaySettingsError("Could not read the AirPlay speaker name.") from exc


def _write_name(path: Path, name: str) -> None:
    temporary = None
    try:
        # Raw UTF-8 plus JSON's quote/backslash escaping is valid libconfig.
        # This dedicated include cannot alter routing or inject extra settings.
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            output.write("name = " + json.dumps(name, ensure_ascii=False) + ";\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def restart_airplay() -> None:
    if not hasattr(os, "getuid"):
        raise AirPlaySettingsError("AirPlay control requires a Linux user service.")
    environment = os.environ.copy()
    runtime = f"/run/user/{os.getuid()}"
    environment["XDG_RUNTIME_DIR"] = runtime
    environment["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime}/bus"
    # Fixed argv and the same UID's user manager: no sudo or shell commands are
    # exposed to web requests, and Defrost's service is never restarted here.
    for action in (["restart"], ["is-active", "--quiet"]):
        subprocess.run(
            ["systemctl", "--user", *action, "shairport-sync.service"],
            env=environment, check=True, capture_output=True, timeout=15,
        )


def restart_receiver() -> None:
    # Serialize with name updates so a manual restart cannot observe a name
    # change before its apply or rollback has completed.
    with _lock:
        try:
            restart_airplay()
        except (OSError, subprocess.SubprocessError) as exc:
            raise AirPlaySettingsError("Could not restart AirPlay and confirm it is running.") from exc


def save_name(path: Path, value: str) -> str:
    name = validate_name(value)
    with _lock:
        previous = read_name(path)
        if name == previous:
            return name
        try:
            _write_name(path, name)
            restart_airplay()
        except (OSError, subprocess.SubprocessError, AirPlaySettingsError) as exc:
            # Restore the last working name on apply failure. A failed recovery
            # still returns an error; the UI must not claim a successful rename.
            try:
                _write_name(path, previous)
                restart_airplay()
            except (OSError, subprocess.SubprocessError, AirPlaySettingsError):
                pass
            raise AirPlaySettingsError("Could not apply the AirPlay name. Refresh to check its state.") from exc
    return name
