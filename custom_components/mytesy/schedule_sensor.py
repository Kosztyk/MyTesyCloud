"""Schedule editor link and live program data for each TESY device."""
from urllib.parse import urlencode

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .schedule import _program_items, checked_device_items


def migrate_editor_unique_id(hass, editor):
    """Keep the original entity ID and customizations when an editor gains an account ID."""
    registry = er.async_get(hass)
    if registry.async_get_entity_id("sensor", DOMAIN, editor.unique_id):
        return
    old_id = registry.async_get_entity_id("sensor", DOMAIN, f"{editor.mac}_schedule_editor")
    if old_id is None:
        return
    old_entry = registry.async_get(old_id)
    if old_entry is not None and old_entry.config_entry_id == editor.entry_id:
        registry.async_update_entity(old_id, new_unique_id=editor.unique_id)


class TesyScheduleEditor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Schedule editor"
    _attr_icon = "mdi:calendar-edit"
    _attr_native_value = "Open"
    _unrecorded_attributes = frozenset({"mytesy_schedule_editor", "editor_url", "program_intervals", "device_model", "entry_id"})

    def __init__(self, coordinator, mac, entry_id):
        super().__init__(coordinator)
        self.mac = mac
        self.entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_{mac}_schedule_editor"
        self._attr_device_info = {"identifiers": {(DOMAIN, mac)}}
        self._editor_url = "/mytesy-schedules?" + urlencode({"mac": mac, "entry_id": entry_id})

    @property
    def extra_state_attributes(self):
        row = (self.coordinator.data or {}).get(self.mac) or {}
        state = row.get("state") or {}
        device = row.get("device") or {}
        raw = state.get("program")
        try:
            items = checked_device_items(row, self.mac)
            editable = self.coordinator.last_update_success
        except (ValueError, TypeError):
            items = _program_items(raw)
            editable = False
        clean = [{k: v for k, v in item.items() if k in {"day", "from", "to", "temp", "program_number"}}
                 for item in items[:336]]
        status = str(state.get("programStatus")).lower()
        status_display = "Status unavailable"
        if status in {"on", "true", "1", "enabled"}:
            status_display = "Enabled"
        elif status in {"off", "false", "0", "disabled"}:
            status_display = "Disabled"
        program_switch = er.async_get(self.hass).async_get_entity_id("switch", DOMAIN, f"{self.mac}_setting_programStatus")
        return {
            "mytesy_schedule_editor": True,
            "editor_url": self._editor_url,
            "entry_id": self.entry_id,
            "program_intervals": clean,
            "program_data_available": editable or isinstance(raw, (list, dict)),
            "program_editable": editable,
            "device_name": row.get("name", "TESY"),
            "device_model": str(device.get("model_type") or device.get("model") or ""),
            "program_status_display": status_display,
            "program_status": state.get("programStatus"),
            "program_switch_entity_id": program_switch,
        }
