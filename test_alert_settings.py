import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from alert_settings import SettingsError, load_alert_settings, save_alert_settings


class AlertSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "settings.json"

    def test_missing_settings_preserve_enabled_default_without_writing(self):
        self.assertEqual(load_alert_settings(self.path), {"alerts_enabled": True, "generation": 0})
        self.assertFalse(self.path.exists())

    def test_disabling_invalidates_old_requests_even_after_rapid_reenable(self):
        self.assertEqual(save_alert_settings(self.path, False), {"alerts_enabled": False, "generation": 1})
        self.assertEqual(save_alert_settings(self.path, True), {"alerts_enabled": True, "generation": 1})
        self.assertEqual(load_alert_settings(self.path), {"alerts_enabled": True, "generation": 1})
        self.assertEqual(save_alert_settings(self.path, False)["generation"], 2)
        self.assertEqual(save_alert_settings(self.path, False)["generation"], 2)

    def test_corrupt_existing_state_is_not_silently_reset(self):
        for state in ("broken", "[]", '{}', '{"alerts_enabled":1,"generation":0}',
                      '{"alerts_enabled":true,"generation":true}', '{"alerts_enabled":true,"generation":-1}'):
            with self.subTest(state=state):
                self.path.write_text(state)
                with self.assertRaises(SettingsError):
                    load_alert_settings(self.path)
                with self.assertRaises(SettingsError):
                    save_alert_settings(self.path, True)
                self.assertEqual(self.path.read_text(), state)

    def test_failed_atomic_replace_preserves_previous_state_and_cleans_temporary(self):
        save_alert_settings(self.path, True)
        with patch("alert_settings.os.replace", side_effect=PermissionError("private details")):
            with self.assertRaises(SettingsError):
                save_alert_settings(self.path, False)
        self.assertTrue(load_alert_settings(self.path)["alerts_enabled"])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_read_failure_is_distinct_from_missing_file(self):
        with patch.object(Path, "open", side_effect=PermissionError("denied")):
            with self.assertRaises(SettingsError):
                load_alert_settings(self.path)

    def test_non_boolean_cannot_be_saved(self):
        for value in (1, 0, "false", None):
            with self.subTest(value=value), self.assertRaises(SettingsError):
                save_alert_settings(self.path, value)

    def test_concurrent_disables_share_one_generation_transition(self):
        results = []
        threads = [threading.Thread(target=lambda: results.append(save_alert_settings(self.path, False))) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(results), 8)
        self.assertEqual(results, [{"alerts_enabled": False, "generation": 1}] * 8)


if __name__ == "__main__":
    unittest.main()
