"""Native weekly TESY programming through the Home Assistant calendar UI."""
from __future__ import annotations
from datetime import datetime, timedelta
import logging
import re
from homeassistant.components.calendar import CalendarEntity, CalendarEvent, CalendarEntityFeature
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from homeassistant.exceptions import HomeAssistantError
from .const import DOMAIN
from .device_families import supports_convector
from .schedule import (_program_items, _as_weekday, minutes, calendar_interval,
                       async_write_interval, async_remove_interval, checked_device_items)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(TesyWeeklyCalendar(coordinator, mac)
                       for mac, row in (coordinator.data or {}).items()
                       if supports_convector(row.get("device") or {}))


class TesyWeeklyCalendar(CoordinatorEntity, CalendarEntity):
    """Display/edit recurring native weekly intervals."""
    _attr_has_entity_name = True
    _attr_name = "Weekly Heating Program"

    def __init__(self, coordinator, mac):
        super().__init__(coordinator)
        self.mac = mac
        self._attr_unique_id = f"{mac}_weekly_calendar"
        self._attr_device_info = {"identifiers": {(DOMAIN, mac)}}

    def _state(self):
        return (self.coordinator.data or {}).get(self.mac, {}).get("state") or {}

    @property
    def supported_features(self):
        try:
            if not self.coordinator.last_update_success:
                return 0
            checked_device_items((self.coordinator.data or {}).get(self.mac) or {}, self.mac)
        except (ValueError, TypeError):
            return 0
        return CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.UPDATE_EVENT | CalendarEntityFeature.DELETE_EVENT

    def _tz(self):
        row = (self.coordinator.data or {}).get(self.mac, {})
        return row.get("schedule_time_zone") or dt_util.get_default_time_zone()

    def _intervals(self, start_date, end_date):
        items = _program_items(self._state().get("program"))
        tz = self._tz()
        result = []
        for item in items:
            weekday = _as_weekday(item.get("day"))
            if weekday is None:
                continue
            try:
                start_minutes = minutes(item["from"])
                end_minutes = minutes(item["to"], end=True)
            except (ValueError, KeyError, TypeError):
                _LOGGER.debug("Unrecognized TESY program interval for %s", self.mac)
                continue
            if end_minutes <= start_minutes:
                continue
            first = (weekday - start_date.weekday()) % 7
            for offset in range(first, (end_date - start_date).days + 1, 7):
                base = datetime.combine(start_date + timedelta(days=offset), datetime.min.time(), tzinfo=tz)
                start = base + timedelta(minutes=start_minutes)
                end = base + timedelta(minutes=end_minutes)
                # Expand weekly wall-clock starts in device time. A local start
                # in a spring-forward gap has no occurrence in that week.
                if datetime.fromtimestamp(start.timestamp(), tz) != start:
                    continue
                end = datetime.fromtimestamp(end.timestamp(), tz)
                result.append(CalendarEvent(
                    start=start, end=end,
                    summary=f"Heat {item.get('temp', '?')}°C",
                    uid=str(item.get("program_number", "")),
                    recurrence_id=start.strftime("%Y%m%dT%H%M%S"),
                    rrule="FREQ=WEEKLY",
                    description=f"Weekly TESY program #{item.get('program_number', '?')}. Changes apply to the entire series.",
                ))
        return result

    @property
    def event(self):
        now = dt_util.now().astimezone(self._tz())
        items = self._intervals(now.date(), (now + timedelta(days=8)).date())
        return next((e for e in sorted(items, key=lambda v: v.start.timestamp())
                     if e.end.timestamp() > now.timestamp()), None)

    async def async_get_events(self, hass, start_date, end_date):
        start_date, end_date = start_date.astimezone(self._tz()), end_date.astimezone(self._tz())
        return sorted(
            (event for event in self._intervals(start_date.date(), end_date.date())
             if event.end.timestamp() > start_date.timestamp() and event.start.timestamp() < end_date.timestamp()),
            key=lambda event: event.start.timestamp(),
        )

    def _candidate(self, event, fallback=None):
        summary = str(event.get("summary") or "")
        number = r"[-+]?\d+(?:[.,]\d+)?"
        # A room number in "Room 12 – Heat 22°C" is not a setpoint.
        matches = re.findall(rf"({number})\s*°?\s*C\b", summary, re.IGNORECASE) or re.findall(number, summary)
        if len(matches) > 1:
            raise HomeAssistantError("Specify one target temperature in the event title")
        temp = float(matches[0].replace(",", ".")) if matches else fallback
        if temp is None:
            raise HomeAssistantError("Event title must contain target temperature, e.g. 'Heat 22°C'")
        try:
            candidate = calendar_interval(event.get("start", event.get("dtstart")), event.get("end", event.get("dtend")), temp, self._tz())
        except (ValueError, TypeError) as err:
            raise HomeAssistantError(str(err)) from None
        rule = event.get("rrule")
        if rule:
            weekday = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")[candidate["day"]]
            fields = str(rule).upper().split(";")
            if "FREQ=WEEKLY" not in fields or any(field not in {
                "FREQ=WEEKLY", "INTERVAL=1", f"BYDAY={weekday}"
            } for field in fields):
                raise HomeAssistantError("TESY supports a weekly interval on one weekday with no end date")
        return candidate

    async def async_create_event(self, **kwargs):
        await async_write_interval(self.coordinator, self.mac, self._candidate(kwargs))

    async def async_update_event(self, uid, event, recurrence_id=None, recurrence_range=None):
        current = next((i for i in _program_items(self._state().get("program"))
                        if str(i.get("program_number")) == str(uid)), None)
        if current is None:
            raise HomeAssistantError("TESY program no longer exists")
        if recurrence_id or recurrence_range:
            raise HomeAssistantError("TESY can update only the entire weekly interval")
        await async_write_interval(self.coordinator, self.mac, self._candidate(event, current.get("temp")), previous=uid)

    async def async_delete_event(self, uid, recurrence_id=None, recurrence_range=None):
        if recurrence_id or recurrence_range:
            raise HomeAssistantError("TESY can delete only the entire weekly interval")
        await async_remove_interval(self.coordinator, self.mac, uid)
