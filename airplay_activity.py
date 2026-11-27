"""Share AirPlay session transitions between Shairport Sync and the listener."""

import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


# Both services run as the same account. Keep transient state with that user's
# runtime files so it cannot survive reboot or be included in code deploys.
STATE_PATH = Path(f"/run/user/{os.getuid()}/frostbyte-airplay.state") if hasattr(os, "getuid") else None


def read_activity(path: Path | None) -> tuple[bool, str]:
    if path is None:
        return False, ""
    try:
        state, token = path.read_text(encoding="ascii").split()
    except FileNotFoundError:
        return False, ""
    if state not in ("playing", "idle"):
        raise ValueError("Invalid AirPlay activity state")
    return state == "playing", token


def write_activity(path: Path, playing: bool) -> None:
    # Retain the session token on stop so a complete start/stop between queue
    # checks still invalidates requests admitted before the music started.
    token = uuid4().hex
    if not playing:
        try:
            token = read_activity(path)[1] or token
        except ValueError:
            # A receiver restart can repair malformed state. A fresh token
            # keeps any requests accepted before the corruption ineligible.
            pass
    state = "playing" if playing else "idle"
    output = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(output.name)
    try:
        with output:
            output.write(f"{state} {token}\n".encode("ascii"))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def alert_command_lock(path: Path):
    import fcntl

    # The receiver waits on this lock after publishing the start transition.
    # The listener holds it until the cancelled audio process has exited.
    with path.with_suffix(".lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


if __name__ == "__main__":
    if STATE_PATH is None or sys.argv[1:] not in (["start"], ["stop"]):
        raise SystemExit("Usage: airplay_activity.py start|stop (Linux user session required)")
    write_activity(STATE_PATH, sys.argv[1] == "start")
    if sys.argv[1] == "start":
        with alert_command_lock(STATE_PATH):
            pass
