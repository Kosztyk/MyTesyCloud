"""Exercise the calendar entry points against a simulated cloud device."""
import ast
from datetime import datetime, timedelta, timezone
import logging
import re
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from test_native_schedule import COMP, HomeAssistantError, S


def load_node(filename, name, namespace):
    source = COMP / filename
    tree = ast.parse(source.read_text())
    node = next(n for n in ast.walk(tree) if getattr(n, "name", None) == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), "exec"), namespace)
    return namespace[name]


class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator


async def resolve_zone(name):
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return None


class ScheduleCalendar(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tz = SimpleNamespace(
            get_default_time_zone=lambda: timezone.utc,
            async_get_time_zone=AsyncMock(side_effect=resolve_zone),
        )
        self.device = {"mac": "AA", "model": "cn05uv", "timezone": "Europe/Bucharest",
                       "state": {"program": {}}}
        self.commands = []
        api = SimpleNamespace(async_get_my_devices=AsyncMock(return_value={"AA": self.device}),
                              async_send_command=self.send)
        self.coordinator = SimpleNamespace(data={}, api=api, _history=None, last_update_success=True,
                                           hass=SimpleNamespace(data={'mytesy': {}}))
        poll = load_node("coordinator.py", "_async_update_data", {
            "Any": object, "dt_util": self.tz, "_guess_device_name": lambda device, mac: mac,
            "TesyCloudAuthError": PermissionError, "TesyCloudError": RuntimeError,
        })

        async def refresh():
            self.coordinator.data = await poll(self.coordinator)

        self.coordinator.async_refresh = refresh
        await refresh()
        calendar = load_node("calendar.py", "TesyWeeklyCalendar", {
            **vars(S), "dt_util": self.tz, "datetime": datetime, "timedelta": timedelta, "re": re,
            "CoordinatorEntity": CoordinatorEntity, "CalendarEntity": object, "CalendarEvent": SimpleNamespace,
            "CalendarEntityFeature": SimpleNamespace(CREATE_EVENT=1, UPDATE_EVENT=2, DELETE_EVENT=4),
            "_LOGGER": logging.getLogger(__name__), "DOMAIN": "mytesy",
        })
        self.calendar = calendar(self.coordinator, "AA")
        wait = patch.object(S.asyncio, "sleep", AsyncMock())
        wait.start()
        self.addCleanup(wait.stop)

    async def send(self, device, command, payload):
        self.commands.append((command, payload.copy()))
        rows = device["state"]["program"]
        number = payload["program_number"]
        if command == "deleteProgram":
            del rows[number]
        else:
            rows[number] = {key: value for key, value in payload.items() if key != "program_number"}

    async def test_device_local_sunday_edit_across_midnight_and_delete(self):
        start = datetime(2026, 12, 6, 21, 30, tzinfo=timezone.utc)
        end = start + timedelta(minutes=30)
        await self.calendar.async_create_event(dtstart=start, dtend=end, summary="Heat 22°C")
        events = await self.calendar.async_get_events(None, start, end)
        self.assertEqual([(e.uid, e.start, e.end) for e in events], [("336", start, end)])
        self.assertEqual(self.commands, [("setProgram", S.interval(6, "23:30", "24:00", 22))])
        self.assertEqual(await self.calendar.async_get_events(None, end, end + timedelta(hours=1)), [])

        await self.calendar.async_update_event("336", {"dtstart": end, "dtend": end + timedelta(minutes=30)})
        self.assertEqual(self.commands[1:], [("deleteProgram", {"program_number": "336"}),
                                              ("setProgram", S.interval(0, "00:00", "00:30", 22))])
        await self.calendar.async_delete_event("1")
        self.assertEqual(self.device["state"]["program"], {})

    async def test_missing_unknown_and_changed_device_timezone(self):
        for name in (None, "Invalid/Test", "America/New_York"):
            self.device["timezone"] = name
            await self.coordinator.async_refresh()
            expected = ZoneInfo(name) if name == "America/New_York" else timezone.utc
            with self.subTest(name=name):
                self.assertEqual(self.calendar._tz(), expected)

    async def test_weekly_events_continue_beyond_ten_weeks(self):
        self.device["state"]["program"] = {"17": S.interval(0, "08:00", "08:30", 22)}
        start = datetime(2026, 12, 7, tzinfo=timezone.utc)
        events = await self.calendar.async_get_events(None, start, start + timedelta(days=78))
        self.assertEqual(len(events), 12)
        self.assertEqual(events[-1].start.date(), (start + timedelta(days=77)).date())

    async def test_dst_fold_query_does_not_return_an_already_ended_occurrence(self):
        row = S.interval(6, '03:00', '03:30', 22)
        self.device['state']['program'] = [row]
        # 03:00 occurs at both 00:00 UTC and 01:00 UTC on this date.
        first = datetime(2026, 10, 25, 0, 0, tzinfo=timezone.utc)
        events = await self.calendar.async_get_events(None, first, first + timedelta(minutes=5))
        self.assertEqual(len(events), 1)
        second = first + timedelta(hours=1)
        self.assertEqual(await self.calendar.async_get_events(None, second, second + timedelta(minutes=5)), [])

    async def test_dst_gap_skips_the_missing_start_only_for_that_week(self):
        self.device['state']['program'] = [S.interval(6, '03:00', '04:00', 22)]
        start = datetime(2026, 3, 28, 22, tzinfo=timezone.utc)
        events = await self.calendar.async_get_events(None, start, start + timedelta(days=8))
        self.assertEqual([event.start.day for event in events], [5])
        zone = ZoneInfo('Europe/Bucharest')
        with self.assertRaisesRegex(HomeAssistantError, 'does not exist'):
            await self.calendar.async_create_event(
                dtstart=datetime(2026, 3, 29, 3, 30, tzinfo=zone),
                dtend=datetime(2026, 3, 29, 4, 30, tzinfo=zone), summary='Heat 22°C',
            )

    async def test_invalid_calendar_edit_preserves_the_original(self):
        start = datetime(2026, 12, 7, 6, tzinfo=timezone.utc)
        end = start + timedelta(hours=1)
        await self.calendar.async_create_event(dtstart=start, dtend=end, summary="Heat 22°C")
        for summary, stop in [("Heat 31°C", end), ("Heat 21.5°C", end), ("Heat 22°C", end + timedelta(minutes=1))]:
            with self.subTest(summary=summary, end=stop), self.assertRaises(HomeAssistantError):
                await self.calendar.async_update_event("17", {"dtstart": start, "dtend": stop, "summary": summary})
        self.assertEqual(self.commands, [("setProgram", S.interval(0, "08:00", "09:00", 22))])

    async def test_recurring_calendar_actions_keep_the_whole_weekly_rule(self):
        start = datetime(2026, 12, 7, 6, tzinfo=timezone.utc)
        end = start + timedelta(hours=1)
        fields = dict(dtstart=start, dtend=end, summary="Room 12 – Heat 22°C", rrule="FREQ=WEEKLY")
        await self.calendar.async_create_event(**fields)
        event, = await self.calendar.async_get_events(None, start, end)
        self.assertEqual((event.rrule, event.recurrence_id), ("FREQ=WEEKLY", "20261207T080000"))
        with self.assertRaisesRegex(HomeAssistantError, "entire weekly"):
            await self.calendar.async_delete_event(event.uid, recurrence_id=event.recurrence_id)
        with self.assertRaisesRegex(HomeAssistantError, "entire weekly"):
            await self.calendar.async_update_event(event.uid, fields, recurrence_id=event.recurrence_id)
        for rule in ("FREQ=DAILY", "FREQ=WEEKLY;COUNT=3", "FREQ=WEEKLY;BYDAY=TU"):
            with self.subTest(rule=rule), self.assertRaises(HomeAssistantError):
                await self.calendar.async_update_event(event.uid, {**fields, "rrule":rule})
        with self.assertRaises(HomeAssistantError):
            await self.calendar.async_update_event(event.uid, {**fields, "summary":"Heat 22,5 °C"})
        self.assertEqual(self.commands, [("setProgram", S.interval(0, "08:00", "09:00", 22))])
        await self.calendar.async_update_event(event.uid, {**fields, "summary":"Heat 23 °C", "rrule":"FREQ=WEEKLY;INTERVAL=1;BYDAY=MO"})
        self.assertEqual(self.commands[-1], ("setProgram", S.interval(0, "08:00", "09:00", 23)))
