"""Shared persisted preference for accepting MQTT speaker alerts."""

import json
import os
import tempfile
import threading
from pathlib import Path


_write_lock = threading.Lock()


class SettingsError(RuntimeError):
    """Alert settings could not be read or durably saved."""


def load_alert_settings(path: Path) -> dict:
    """Missing state preserves legacy playback; corrupt state is never reset silently."""
    try:
        with path.open(encoding="utf-8") as source:
            state = json.load(source)
    except FileNotFoundError:
        return {"alerts_enabled": True, "generation": 0}
    except (OSError, ValueError) as exc:
        raise SettingsError("Could not read alert settings.") from exc
    if (
        not isinstance(state, dict)
        or type(state.get("alerts_enabled")) is not bool
        or type(state.get("generation")) is not int
        or state["generation"] < 0
    ):
        raise SettingsError("Alert settings are invalid.")
    return {"alerts_enabled": state["alerts_enabled"], "generation": state["generation"]}


def save_alert_settings(path: Path, enabled: bool) -> dict:
    """The website is the sole writer; serialize its concurrent request threads."""
    if type(enabled) is not bool:
        raise SettingsError("Alerts enabled must be a Boolean.")
    with _write_lock:
        previous = load_alert_settings(path)
        state = {
            "alerts_enabled": enabled,
            # Increment only on disabling. A rapid off/on must still invalidate
            # requests accepted before off, even if the worker never observed it.
            "generation": previous["generation"] + int(previous["alerts_enabled"] and not enabled),
        }
        temporary_path = None
        try:
            # Same-directory replacement keeps readers on a complete old or new
            # JSON document; never truncate the live state file in place.
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as output:
                temporary_path = Path(output.name)
                json.dump(state, output)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary_path, path)
        except OSError as exc:
            raise SettingsError("Could not save alert settings.") from exc
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    # Preserve the original save failure rather than replacing
                    # its safe SettingsError with a cleanup exception.
                    pass
        return state
