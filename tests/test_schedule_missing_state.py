"""Protect missing-schedule behavior in the frontend and switch."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from test_schedule_calendar import load_node

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "mytesy"

class MissingScheduleTests(unittest.TestCase):
    def test_no_sidebar_instructions_in_editor(self):
        js = (ROOT / "www" / "schedule-editor.js").read_text()
        self.assertNotIn("Use the device switch", js)
        self.assertIn("Schedule not reported", js)
        self.assertIn("!this.scheduleReported", js)
    def test_existing_switch_is_kept_but_unavailable_when_cloud_missing(self):
        py = (ROOT / "switch.py").read_text()
        self.assertIn('field == "programStatus"', py)
        self.assertIn('state.get("programStatus") is not None', py)
    def test_schedule_sensor_distinguishes_missing_and_empty(self):
        py = (ROOT / "schedule_sensor.py").read_text()
        self.assertIn('isinstance(raw, (list, dict))',py)
        self.assertIn('program_status_display',py)

    def test_only_the_owning_account_migrates_a_legacy_editor(self):
        registry = Mock()
        editor = SimpleNamespace(mac="AA:BB", entry_id="account-a", unique_id="account-a_AA:BB_schedule_editor")
        old_id = "sensor.custom_heater_editor"
        def lookup(domain, platform, unique_id):
            self.assertEqual((domain, platform), ("sensor", "mytesy"))
            return old_id if unique_id == "AA:BB_schedule_editor" else None
        registry.async_get_entity_id.side_effect = lookup
        migrate = load_node("schedule_sensor.py", "migrate_editor_unique_id", {
            "er": SimpleNamespace(async_get=lambda hass: registry), "DOMAIN":"mytesy",
        })
        registry.async_get.return_value = SimpleNamespace(config_entry_id="account-b")
        migrate(None, editor)
        registry.async_update_entity.assert_not_called()
        registry.async_get.return_value = SimpleNamespace(config_entry_id="account-a")
        migrate(None, editor)
        registry.async_update_entity.assert_called_once_with(old_id, new_unique_id=editor.unique_id)
        registry.async_update_entity.reset_mock()
        registry.async_get_entity_id.side_effect = lambda *args: old_id
        migrate(None, editor)
        registry.async_update_entity.assert_not_called()
