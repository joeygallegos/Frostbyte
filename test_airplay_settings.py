import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from airplay_settings import AirPlaySettingsError, read_name, save_name, validate_name


class AirPlayNameTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "airplay-name.conf"
        self.path.write_text('name = "FrostByte02";\n')

    def test_rename_roundtrips_spaces_unicode_and_config_metacharacters(self):
        for name in ("Backyard speakers", "Front yard", 'Joey\'s "speakers" \\ patio', "Patio ☀"):
            with self.subTest(name=name), patch("airplay_settings.restart_airplay") as restart:
                self.assertEqual(save_name(self.path, name), name)
                self.assertEqual(read_name(self.path), name)
                restart.assert_called_once_with()

    def test_invalid_names_cannot_change_configuration_or_restart(self):
        for name in (None, 1, "", "  ", "a\nb", "a\x00b", "%H", "x" * 51, "☀" * 17, "\ud800"):
            with self.subTest(name=repr(name)), patch("airplay_settings.restart_airplay") as restart:
                with self.assertRaises(ValueError):
                    save_name(self.path, name)
                self.assertEqual(read_name(self.path), "FrostByte02")
                restart.assert_not_called()

    def test_unchanged_name_does_not_interrupt_music(self):
        with patch("airplay_settings.restart_airplay") as restart:
            self.assertEqual(save_name(self.path, " FrostByte02 "), "FrostByte02")
            restart.assert_not_called()

    def test_restart_failure_restores_previous_name(self):
        error = subprocess.CalledProcessError(1, "systemctl")
        with patch("airplay_settings.restart_airplay", side_effect=[error, None]) as restart:
            with self.assertRaises(AirPlaySettingsError):
                save_name(self.path, "Backyard speakers")
        self.assertEqual(read_name(self.path), "FrostByte02")
        self.assertEqual(restart.call_count, 2)

    def test_failed_atomic_write_preserves_previous_file(self):
        with patch("airplay_settings.os.replace", side_effect=PermissionError("private path")), patch("airplay_settings.restart_airplay"):
            with self.assertRaises(AirPlaySettingsError):
                save_name(self.path, "Front yard")
        self.assertEqual(read_name(self.path), "FrostByte02")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_missing_or_corrupt_fragment_is_not_overwritten(self):
        self.path.write_text('general = { name = "Other"; };')
        with self.assertRaises(AirPlaySettingsError):
            save_name(self.path, "Front yard")
        self.path.unlink()
        with self.assertRaises(AirPlaySettingsError):
            read_name(self.path)

    def test_restart_targets_only_fixed_user_service(self):
        from airplay_settings import restart_airplay
        with patch("airplay_settings.os.getuid", return_value=1000, create=True), patch("airplay_settings.subprocess.run") as run:
            restart_airplay()
        self.assertEqual([call.args[0] for call in run.call_args_list], [
            ["systemctl", "--user", "restart", "shairport-sync.service"],
            ["systemctl", "--user", "is-active", "--quiet", "shairport-sync.service"],
        ])
        self.assertEqual(run.call_args.kwargs["timeout"], 15)
        self.assertEqual(run.call_args.kwargs["env"]["XDG_RUNTIME_DIR"], "/run/user/1000")
        self.assertNotIn("shell", run.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
