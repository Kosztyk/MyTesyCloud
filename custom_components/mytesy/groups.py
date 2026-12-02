"""Interpret group lists returned by MyTESY's group endpoint."""


def group_records(raw):
    """Return records from either known response shape, or None for unknown data."""
    if isinstance(raw, dict):
        for field in ("groups", "data"):
            if field in raw:
                raw = raw[field]
                break
    if isinstance(raw, dict):
        raw = list(raw.values())
    if isinstance(raw, list) and all(isinstance(record, dict) for record in raw):
        return raw
    return None


def complete_group_edit(payload, raw):
    """Supply the app's complete edit payload while retaining omitted fields."""
    current = next(
        (group for group in group_records(raw) or [] if str(group.get("id")) == str(payload["id"])),
        None,
    )
    if current is None:
        raise ValueError("The group could not be found in the current MyTESY group list")
    name = payload.get("name", current.get("name"))
    devices = payload.get("devices", current.get("devices"))
    if not isinstance(name, str) or not name.strip():
        raise ValueError("A group edit requires a nonempty name")
    if not isinstance(devices, list) or not all(isinstance(mac, str) for mac in devices):
        raise ValueError("MyTESY did not report this group's device membership")
    return {"id": payload["id"], "name": name, "devices": devices}
