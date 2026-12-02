"""Interpret temperature readings reported by the MyTESY cloud."""

from math import isfinite
from typing import Any


def temperature_reading(value: Any) -> float | None:
    """Return a finite native Celsius reading, including a numeric string."""
    if isinstance(value, bool):
        return None
    try:
        reading = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return reading if isfinite(reading) else None


def convector_target_temperature(state: dict[str, Any]) -> float | None:
    """Use a profile's active target, or the user's saved manual setpoint."""
    if state.get("status") not in ("off", False) and state.get("mode") not in (None, "", "heating", "off"):
        active_target = temperature_reading(state.get("target"))
        if active_target is not None and active_target > 0:
            return active_target
    return temperature_reading(state.get("temp"))
