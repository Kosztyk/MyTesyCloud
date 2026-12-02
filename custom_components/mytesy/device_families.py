"""Route MyTESY appliance identities to their native command families."""


def device_family(device):
    model = str(device.get("model") or "").strip().upper().replace("-", "_")
    if model in {"CN05UV", "CN06UV", "CN06AS", "CN05", "CN06"}:
        return "convector"
    if model.startswith("HPWH4_11_") or model == "HPWH4_11":
        return "heat_pump"
    if model == "B15" or model.startswith("B15_"):
        return "boiler_b15"
    if model == "E32" or model.startswith("E32_"):
        return "boiler_e32"
    return "unsupported"


def supports_convector(device):
    """Whether the CN05/CN06 command and weekly program contract applies."""
    return device_family(device) == "convector"
