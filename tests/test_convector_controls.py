"""CN05/CN06 command payloads, native settings and offline MQTT behavior."""

import ast
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_http_error_privacy import API

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "mytesy"
FAMILIES = runpy.run_path(str(COMPONENT / "device_families.py"))


def number_platform():
    path = COMPONENT / "number.py"
    module = ast.parse(path.read_text())
    module.body = [node for node in module.body if not isinstance(node, ast.ImportFrom)]

    class CoordinatorEntity:
        def __init__(self, coordinator):
            self.coordinator = coordinator

    namespace = {
        **runpy.run_path(str(COMPONENT / "const.py")),
        "CoordinatorEntity": CoordinatorEntity,
        "NumberEntity": object,
        "UnitOfTemperature": SimpleNamespace(CELSIUS="°C"),
        "supports_convector": FAMILIES["supports_convector"],
        "HomeAssistantError": ValueError,
    }
    exec(compile(module, str(path), "exec"), namespace)
    return SimpleNamespace(**namespace)


class ConvectorControls(unittest.IsolatedAsyncioTestCase):
    async def test_native_target_bounds_and_unit_conversion_rounding(self):
        api = API.TesyCloudApi(None, "user", "password", "123", "app")
        api.async_send_command = AsyncMock()
        for value, expected in ((10, 10), (30.0, 30), (20.6, 21)):
            self.assertEqual(await api.async_set_temperature({}, value), expected)
            api.async_send_command.assert_awaited_with({}, "setTemp", {"temp": expected})
        api.async_send_command.reset_mock()
        for value in (9, 31, float("nan"), True):
            with self.assertRaises(API.TesyCloudError):
                await api.async_set_temperature({}, value)
        api.async_send_command.assert_not_awaited()

    async def test_comfort_eco_and_correction_limits(self):
        platform = number_platform()
        device = {"model": "cn05uv"}
        coordinator = SimpleNamespace(
            data={"AA": {"device": device, "state": {"ecoTemp": {"time": 480, "temp": 18}}}},
            api=SimpleNamespace(async_send_command=AsyncMock()),
            async_request_refresh=AsyncMock(),
        )
        for field, command, low, high in (("ecoTemp", "setEcoTemp", 10, 30),
                                         ("comfortTemp", "setComfortTemp", 10, 30),
                                         ("TCorrection", "setTCorrection", -4, 4)):
            setting = platform.TesySettingNumber(coordinator, "AA", field)
            self.assertEqual((setting._attr_native_min_value, setting._attr_native_max_value), (low, high))
            await setting.async_set_native_value(low)
            expected = {"temp": low}
            if field == "ecoTemp":
                expected["time"] = 480
            coordinator.api.async_send_command.assert_awaited_with(device, command, expected)
            coordinator.api.async_send_command.reset_mock()
            for invalid in (low - 1, high + 1, True):
                with self.assertRaises(ValueError):
                    await setting.async_set_native_value(invalid)
            coordinator.api.async_send_command.assert_not_awaited()

    def test_active_profile_target_and_manual_fallback(self):
        readings = runpy.run_path(str(COMPONENT / "temperature.py"))
        target = readings["convector_target_temperature"]
        state = {"mode": "eco", "status": "on", "target": "18", "temp": "22"}
        self.assertEqual(target(state), 18)
        self.assertEqual(target({**state, "mode": "program"}), 18)
        for inactive in ({"mode": "heating"}, {"status": "off"}, {"target": 0}, {"target": None}):
            self.assertEqual(target({**state, **inactive}), 22)
        for invalid in (None, True, "", "nan", "-inf"):
            self.assertIsNone(readings["temperature_reading"](invalid))

    def test_only_compatible_model_families_use_convector_controls(self):
        for model in ("CN05", "CN06", "cn06as", "CN06UV", "cn05uv"):
            self.assertTrue(FAMILIES["supports_convector"]({"model": model}))
        for model in ("E32", "B15", "FCU", "1006-v1", "2000-v1", "NEW", None):
            self.assertFalse(FAMILIES["supports_convector"]({"model": model}))

    def test_mqtt_disconnect_distinguishes_queued_and_sent_commands(self):
        client = Mock()
        client.publish.return_value = SimpleNamespace(rc=0)
        transport = SimpleNamespace(Client=Mock(return_value=client), MQTTv311=4,
                                    CallbackAPIVersion=SimpleNamespace(VERSION2=2))
        publisher = API._TesyMqttPublisher("app")
        arguments = dict(mac="AA", model="cn05uv", token="test", command="onOff", payload={"status": "off"})

        def disconnected(sent):
            client.on_connect(client, None, None, 0)
            if sent:
                client.on_publish(client, None, 1)
            client.on_disconnect(client, None, None, 1)

        with patch.dict(API._TesyMqttPublisher.publish.__globals__, mqtt=transport):
            client.loop_start.side_effect = lambda: disconnected(False)
            with self.assertRaisesRegex(API.TesyCloudError, "before the command was sent"):
                publisher.publish(**arguments)
            client.loop_start.side_effect = lambda: disconnected(True)
            publisher.publish(**arguments)
        client_ids = [call.kwargs["client_id"] for call in transport.Client.call_args_list]
        self.assertEqual(len(set(client_ids)), 2)
