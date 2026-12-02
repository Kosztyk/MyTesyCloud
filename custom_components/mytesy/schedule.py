"""CN05/CN06 weekly-program contract reconstructed from MyTESY 3.0.

No vendor source is included. Weekdays and identifiers are native, not ISO.
"""
from __future__ import annotations

import asyncio
import math
import re
from datetime import datetime, timedelta

from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .device_families import supports_convector
from .status import cloud_connected, is_state_fresh


def schedule_integer(value):
    """Accept whole numbers from HA selectors or YAML without truncating them."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Expected a whole number")
    return int(value)


def _as_weekday(day):
    try:
        value = schedule_integer(day)
        return value if 0 <= value <= 6 else None
    except ValueError:
        return None


def minutes(value, *, end=False):
    if end and value == "24:00":
        return 1440
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("Use HH:MM (24:00 is allowed only as the end)")
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def program_number(day, start):
    day = _as_weekday(day)
    minute = minutes(start)
    if day is None or minute % 30:
        raise ValueError("Select Monday–Sunday (0–6) and a half-hour starting time")
    return day * 48 + minute // 30 + 1


def _reported_interval(day, start, end, temp):
    """Read identifiable intervals, including values accepted by older releases."""
    number = program_number(day, start)
    if minutes(end, end=True) <= minutes(start):
        raise ValueError("End must be later on the same day (or 24:00)")
    if isinstance(temp, bool):
        raise ValueError("Invalid temperature")
    temp = float(temp)
    if not math.isfinite(temp):
        raise ValueError("Invalid schedule temperature")
    return {"day": int(day), "from": start, "to": end, "temp": int(temp) if temp.is_integer() else temp,
            "program_number": str(number)}


def interval(day, start, end, temp):
    """Build a writable interval using the MyTESY convector editor's choices."""
    item = _reported_interval(day, start, end, temp)
    if end != "23:59" and minutes(end, end=True) % 30:
        raise ValueError("End on the hour or half-hour, or use 23:59 or 24:00")
    if not isinstance(item["temp"], int) or not 10 <= item["temp"] <= 30:
        raise ValueError("Schedule temperature must be a whole number from 10 to 30°C")
    return item


def _program_items(raw):
    if isinstance(raw, list):
        return [v for v in raw if isinstance(v, dict)]
    if isinstance(raw, dict):
        if isinstance(raw.get("program"), (list, dict)):
            return _program_items(raw["program"])
        return [dict(v, program_number=v.get("program_number", key)) for key, v in raw.items() if isinstance(v, dict)]
    return []


def checked_items(raw):
    """Reject absent, partial, ambiguous and malformed schedules before writes."""
    if isinstance(raw, dict) and "program" in raw:
        if len(raw) != 1:
            raise ValueError("TESY reported an ambiguous nested schedule")
        raw = raw["program"]
    if not isinstance(raw, (list, dict)):
        raise ValueError("TESY has not reported the current schedule")
    if isinstance(raw, dict) and any(not isinstance(value, dict) or
            str(value.get("program_number", key)) != str(key) for key, value in raw.items()):
        raise ValueError("TESY schedule key does not match its program identifier")
    items = _program_items(raw)
    if len(items) != len(raw):
        raise ValueError("TESY reported an unrecognized schedule; inspect it in MyTESY")
    seen = set()
    result = []
    for item in items:
        number = schedule_integer(item.get("program_number"))
        if not 1 <= number <= 336 or number in seen:
            raise ValueError("TESY reported ambiguous program identifiers")
        seen.add(number)
        # Do not silently reinterpret legacy ISO weekdays or arbitrary slots.
        try:
            normalized = _reported_interval(item.get("day"), item.get("from"), item.get("to"), item.get("temp"))
        except (ValueError, TypeError):
            raise ValueError("TESY reported an invalid interval; review the schedule in MyTESY") from None
        if not 5 <= normalized["temp"] <= 35:
            raise ValueError("TESY reported an invalid schedule temperature")
        if int(normalized["program_number"]) != number:
            raise ValueError("Legacy or non-native schedule identifier; review and recreate this interval in MyTESY")
        if isinstance(raw, dict):
            # Dict keys are authoritative too; inconsistent IDs must not be changed.
            if str(number) not in raw and number not in raw:
                raise ValueError("TESY schedule key does not match its program identifier")
        result.append(normalized)
    return result


def validate_overlap(candidate, items, previous=None):
    for item in items:
        if item["program_number"] == previous:
            continue
        if item["program_number"] == candidate["program_number"] or (
            item["day"] == candidate["day"]
            and minutes(candidate["from"]) < minutes(item["to"], end=True)
            and minutes(item["from"]) < minutes(candidate["to"], end=True)
        ):
            raise ValueError("Interval overlaps an existing weekly program")


def calendar_interval(start, end, temp, tz):
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        raise ValueError("Use a timed interval, not an all-day event")
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Use timezone-aware calendar times")
    start, end = start.astimezone(tz), end.astimezone(tz)
    if start.second or start.microsecond or end.second or end.microsecond:
        raise ValueError("Use minute precision")
    if any(datetime.fromtimestamp(value.timestamp(), tz).replace(tzinfo=None) != value.replace(tzinfo=None)
           for value in (start, end)):
        raise ValueError("This local time does not exist on the selected date")
    if end.timestamp() <= start.timestamp():
        raise ValueError("End must be later than start")
    if end.date() == start.date():
        end_time = end.strftime("%H:%M")
    elif end.date() == start.date() + timedelta(days=1) and end.hour == end.minute == 0:
        end_time = "24:00"
    else:
        raise ValueError("Split overnight intervals into two days")
    return interval(start.weekday(), start.strftime("%H:%M"), end_time, temp)


def _mac_key(mac):
    return mac.replace(":", "").replace("-", "").strip().casefold()


def checked_device_items(row, mac):
    """Return a writable snapshot, including the first-use state of an online CN."""
    device = row.get("device") or {}
    state = row.get("state") or {}
    if not supports_convector(device):
        raise ValueError("This TESY model is read-only for CN05/CN06 schedules")
    reported_mac = device.get("mac") or state.get("mac")
    if not isinstance(reported_mac, str) or _mac_key(reported_mac) != _mac_key(mac):
        raise ValueError("TESY did not report a matching device MAC for this schedule")
    if not cloud_connected(device, state):
        raise ValueError("TESY device state is unavailable")
    if "program" in state and state["program"] is None:
        if device.get("hasInternet") is True or is_state_fresh(state):
            return []
        raise ValueError("TESY has not confirmed an online heater with an empty schedule")
    return checked_items(state.get("program"))


def _get_row(coordinator, mac):
    row = (coordinator.data or {}).get(mac) or {}
    if not row or not getattr(coordinator, "last_update_success", True):
        raise HomeAssistantError("TESY device state is unavailable")
    return row


def _items(coordinator, mac):
    try:
        return checked_device_items(_get_row(coordinator, mac), mac)
    except (ValueError, TypeError) as err:
        raise HomeAssistantError(str(err)) from None


def _lock(coordinator, mac):
    # Two loaded accounts can share the same physical heater.
    locks = coordinator.hass.data[DOMAIN].setdefault("_schedule_locks", {})
    return locks.setdefault(_mac_key(mac), asyncio.Lock())


async def _confirm(coordinator, mac, predicate, *, deleting_last=False):
    # MQTT publish does not acknowledge the physical command. Confirm via a
    # fresh read-back before sending a dependent command or reporting success.
    previous_empty_null = False
    for delay in (2, 2, 3, 5):
        await asyncio.sleep(delay)
        await coordinator.async_refresh()
        try:
            items = _items(coordinator, mac)
        except HomeAssistantError:
            previous_empty_null = False
            continue
        # A partial response must not authorize the second half of an edit.
        # Some online convectors report null again after losing their last slot.
        if coordinator.data[mac]["state"]["program"] is None:
            if not deleting_last or not previous_empty_null:
                previous_empty_null = True
                continue
        else:
            previous_empty_null = False
        if predicate(items):
            return True
    return False


async def async_write_interval(coordinator, mac, candidate, *, previous=None, supplied_number=None):
    try:
        candidate = interval(candidate["day"], candidate["from"], candidate["to"], candidate["temp"])
        if supplied_number is not None and schedule_integer(supplied_number) != int(candidate["program_number"]):
            raise ValueError(
                f"program_number must match slot {candidate['program_number']} for this weekday and start time. "
                "Use native_day (Monday=0) and omit program_number to calculate it automatically."
            )
        previous = str(schedule_integer(previous)) if previous is not None else None
        if previous is not None and not 1 <= int(previous) <= 336:
            raise ValueError("Invalid previous program identifier")
    except (ValueError, TypeError, KeyError) as err:
        raise HomeAssistantError(str(err)) from None
    async with _lock(coordinator, mac):
        await coordinator.async_refresh()
        items = _items(coordinator, mac)
        old = next((i for i in items if i["program_number"] == previous), None)
        if previous is not None and old is None:
            raise HomeAssistantError("The original TESY interval no longer exists")
        if old is None and candidate in items:
            return
        try:
            validate_overlap(candidate, items, previous)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from None
        if old == candidate:
            return
        if old is not None:
            await coordinator.api.async_send_command(_get_row(coordinator, mac)["device"], "deleteProgram", {"program_number": previous})
            if not await _confirm(coordinator, mac, lambda rows: all(i["program_number"] != previous for i in rows),
                                  deleting_last=len(items) == 1):
                raise HomeAssistantError("Deletion was not confirmed; replacement was not sent. Check MyTESY before retrying.")
            try:
                validate_overlap(candidate, _items(coordinator, mac))
            except (ValueError, HomeAssistantError) as err:
                raise HomeAssistantError("Original interval deleted, but replacement blocked; check MyTESY.") from err
        try:
            await coordinator.api.async_send_command(_get_row(coordinator, mac)["device"], "setProgram", candidate)
            if not await _confirm(coordinator, mac, lambda rows: candidate in rows):
                raise HomeAssistantError("Program write was not confirmed; inspect MyTESY before retrying.")
        except Exception as err:
            if old is not None:
                raise HomeAssistantError("Original interval was deleted; replacement is unconfirmed. Inspect MyTESY before retrying.") from err
            raise


async def async_remove_interval(coordinator, mac, number):
    try:
        number = str(schedule_integer(number))
        if not 1 <= int(number) <= 336:
            raise ValueError("Invalid program identifier")
    except ValueError as err:
        raise HomeAssistantError(str(err)) from None
    async with _lock(coordinator, mac):
        await coordinator.async_refresh()
        items = _items(coordinator, mac)
        if not any(i["program_number"] == number for i in items):
            raise HomeAssistantError("TESY program no longer exists")
        await coordinator.api.async_send_command(_get_row(coordinator, mac)["device"], "deleteProgram", {"program_number": number})
        if not await _confirm(coordinator, mac, lambda rows: all(i["program_number"] != number for i in rows),
                              deleting_last=len(items) == 1):
            raise HomeAssistantError("Deletion was not confirmed; inspect MyTESY before retrying.")
