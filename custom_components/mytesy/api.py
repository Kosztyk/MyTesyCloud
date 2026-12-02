"""Unofficial MyTESY (TESY Cloud) API client (v4 portal compatible)."""

from __future__ import annotations

import asyncio
import json
import logging
import ssl
import threading
from uuid import uuid4
from typing import Any

import aiohttp
import paho.mqtt.client as mqtt

from .device_families import supports_convector
from .const import (
    CONVECTOR_MAX_TEMPERATURE,
    CONVECTOR_MIN_TEMPERATURE,
    TESY_API_BASE,
    TESY_LANG,
    TESY_MQTT_HOST,
    TESY_MQTT_PASSWORD,
    TESY_MQTT_PORT,
    TESY_MQTT_USERNAME,
    TESY_MQTT_VERSION,
    TESY_ORIGIN,
)

_LOGGER = logging.getLogger(__name__)


class TesyCloudError(Exception):
    """Base error for the MyTESY cloud client."""


class TesyCloudAuthError(TesyCloudError):
    """Authentication/authorization error."""


class _TesyMqttPublisher:
    """Minimal MQTT-over-WebSocket publisher for Tesy cloud commands."""

    def __init__(self, app_id: str) -> None:
        self._app_id = app_id

    def publish(self, *, mac: str, model: str, token: str, command: str, payload: dict[str, Any], request_type: str = "request") -> None:
        connect_event = threading.Event()
        publish_event = threading.Event()
        result: dict[str, Any] = {"connect_rc": None, "publish_rc": None, "published": False}

        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"mytesy_{uuid4().hex[:16]}",
            transport="websockets",
            protocol=mqtt.MQTTv311,
        )
        client.username_pw_set(TESY_MQTT_USERNAME, TESY_MQTT_PASSWORD)
        client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        client.ws_set_options(path="/")

        topic = f"{TESY_MQTT_VERSION}/{mac}/{request_type}/{model}/{token}/{command}"
        body = json.dumps({"app_id": self._app_id, **payload})

        def on_connect(_client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _properties: Any = None) -> None:
            rc = getattr(reason_code, "value", reason_code)
            result["connect_rc"] = int(rc)
            connect_event.set()
            if int(rc) == 0:
                info = _client.publish(topic, body)
                result["publish_rc"] = int(info.rc)
                if int(info.rc) != 0:
                    publish_event.set()
            else:
                publish_event.set()

        def on_publish(_client: mqtt.Client, _userdata: Any, _mid: int, _reason_code: Any = None, _properties: Any = None) -> None:
            result["published"] = True
            publish_event.set()

        def on_disconnect(_client: mqtt.Client, _userdata: Any, _disconnect_flags: Any, reason_code: Any, _properties: Any = None) -> None:
            connect_event.set()
            publish_event.set()

        client.on_connect = on_connect
        client.on_publish = on_publish
        client.on_disconnect = on_disconnect

        try:
            client.connect(TESY_MQTT_HOST, TESY_MQTT_PORT, keepalive=20)
            client.loop_start()

            if not connect_event.wait(10):
                raise TesyCloudError("Timed out connecting to Tesy MQTT broker")

            if result["connect_rc"] != 0:
                raise TesyCloudError(f"Tesy MQTT connect failed: rc={result['connect_rc']}")

            if not publish_event.wait(10):
                raise TesyCloudError("Timed out publishing command to Tesy MQTT broker")

            if result.get("publish_rc") not in (0, None):
                raise TesyCloudError(f"Tesy MQTT publish failed: rc={result['publish_rc']}")

            if not result["published"]:
                raise TesyCloudError("Tesy MQTT disconnected before the command was sent")
        except TesyCloudError:
            raise
        except (OSError, ValueError, RuntimeError) as err:
            raise TesyCloudError("Could not send the command to the Tesy MQTT broker") from err
        finally:
            try:
                client.disconnect()
            except Exception:
                pass
            try:
                client.loop_stop()
            except Exception:
                pass


class TesyCloudApi:
    def __init__(self, session: aiohttp.ClientSession, username: str, password: str, user_id: str, app_id: str) -> None:
        self._session = session
        self._username = username
        self._password = password
        self._user_id = user_id
        self._mqtt = _TesyMqttPublisher(app_id=app_id)

    async def async_resolve_user_id(self) -> str:
        """Log in like the Android MyTESY app and resolve userID automatically."""
        if self._user_id:
            return self._user_id
        headers = {"Origin": TESY_ORIGIN, "Referer": f"{TESY_ORIGIN}/", "Accept": "application/json"}
        try:
            async with self._session.post(
                f"{TESY_API_BASE}/app-user-login",
                json={"email": self._username, "password": self._password},
                headers=headers, timeout=aiohttp.ClientTimeout(total=20),
            ) as response:
                if response.status in (401, 403):
                    raise TesyCloudAuthError("MyTESY rejected credentials")
                response.raise_for_status()
                data = await response.json(content_type=None)
        except TesyCloudAuthError:
            raise
        except aiohttp.ClientResponseError as err:
            raise TesyCloudError(f"MyTESY answered HTTP {err.status}") from None
        except (aiohttp.ClientError, asyncio.TimeoutError):
            raise TesyCloudError("Cannot reach MyTESY authentication service") from None
        except ValueError:
            raise TesyCloudError("Invalid MyTESY authentication response") from None
        if not isinstance(data, dict) or data.get("errors") or not data.get("userID"):
            raise TesyCloudAuthError("MyTESY did not return a user ID; verify email and password")
        self._user_id = str(data["userID"])
        return self._user_id

    async def async_get_my_devices(self) -> dict[str, Any]:
        await self.async_resolve_user_id()
        url = f"{TESY_API_BASE}/get-my-devices"
        params = {
            "userID": self._user_id,
            "userEmail": self._username,
            "userPass": self._password,
            "lang": TESY_LANG,
        }
        headers = {
            "Origin": TESY_ORIGIN,
            "Referer": f"{TESY_ORIGIN}/",
            "Accept": "application/json, text/plain, */*",
        }

        try:
            async with self._session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.status in (401, 403):
                    raise TesyCloudAuthError("MyTESY rejected credentials")
                resp.raise_for_status()
                data = await resp.json(content_type=None)

        # These requests carry userPass in the URL. Never include the original
        # exception or response body, including through a chained traceback.
        except aiohttp.ClientResponseError as err:
            raise TesyCloudError(f"MyTESY answered HTTP {err.status}") from None
        except (aiohttp.ClientError, asyncio.TimeoutError):
            raise TesyCloudError("Cannot reach MyTESY devices service") from None
        except ValueError:
            raise TesyCloudError("Invalid MyTESY devices response") from None

        if isinstance(data, dict) and str(data.get("error", "")) == "1":
            raise TesyCloudAuthError("MyTESY rejected credentials (error=1).")

        if not isinstance(data, dict):
            raise TesyCloudError(f"Unexpected response type: {type(data)}")

        return data

    async def async_get_device_statistics(self, device: dict[str, Any], kind: str, activity: str = "daily") -> Any:
        """Read TESY-app native statistics; never mutate device or energy history."""
        endpoints = {"power": "get-device-power-stat", "temperature": "get-device-temp-stat", "state": "get-device-state-stat"}
        if kind not in endpoints or activity not in {"daily", "weekly", "monthly"}:
            raise ValueError("Unsupported statistics query")
        mac = device.get("mac") or (device.get("state") or {}).get("mac")
        if not mac or device.get("model_id") is None:
            raise TesyCloudError("Missing device MAC or model_id for statistics")
        params = {"userID": self._user_id, "userEmail": self._username, "userPass": self._password,
                  "lang": TESY_LANG, "mac": mac, "model": device["model_id"],
                  "timezone": device.get("timezone") or "UTC", "activity": activity}
        headers = {"Origin": TESY_ORIGIN, "Referer": f"{TESY_ORIGIN}/", "Accept": "application/json"}
        try:
            async with self._session.get(f"{TESY_API_BASE}/{endpoints[kind]}", params=params, headers=headers,
                                         timeout=aiohttp.ClientTimeout(total=20)) as response:
                response.raise_for_status()
                result = await response.json(content_type=None)
        except aiohttp.ClientResponseError as err:
            raise TesyCloudError(f"MyTESY answered HTTP {err.status}") from None
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise TesyCloudError(f"Statistics request failed ({kind})") from None
        if isinstance(result, dict) and str(result.get("error", "0")) == "1":
            raise TesyCloudError("TESY statistics endpoint returned an error")
        return result.get("data", result) if isinstance(result, dict) else result

    async def async_group_request(self, endpoint: str, *, payload: dict[str, Any] | None = None) -> Any:
        """Use the group REST operations seen in the official Android application."""
        allowed = {"get-my-groups", "create-group", "edit-group", "delete-group", "add-device-to-group"}
        if endpoint not in allowed:
            raise ValueError("Unsupported TESY group action")
        credentials = {"userID": self._user_id, "userEmail": self._username,
                       "userPass": self._password, "lang": TESY_LANG}
        headers = {"Origin": TESY_ORIGIN, "Referer": f"{TESY_ORIGIN}/", "Accept": "application/json"}
        try:
            url = f"{TESY_API_BASE}/{endpoint}"
            if endpoint == "get-my-groups":
                async with self._session.get(url, params=credentials, headers=headers,
                                             timeout=aiohttp.ClientTimeout(total=20)) as response:
                    response.raise_for_status()
                    result = await response.json(content_type=None)
            else:
                async with self._session.post(url, json={**credentials, **(payload or {})}, headers=headers,
                                              timeout=aiohttp.ClientTimeout(total=20)) as response:
                    response.raise_for_status()
                    result = await response.json(content_type=None)
        except aiohttp.ClientResponseError as err:
            raise TesyCloudError(f"MyTESY answered HTTP {err.status}") from None
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise TesyCloudError(f"Group request failed ({endpoint})") from None
        if isinstance(result, dict) and (str(result.get("error", "0")) == "1" or result.get("success") is False):
            raise TesyCloudError(f"TESY group operation rejected: {endpoint}")
        return result

    async def async_send_command(
        self,
        device: dict[str, Any],
        command: str,
        payload: dict[str, Any],
        request_type: str = "request",
    ) -> None:
        if not supports_convector(device):
            raise TesyCloudError(
                "This MyTESY appliance is read-only. CN05/CN06 convector commands do not apply to its model."
            )
        mac = str(device.get("mac") or (device.get("state") or {}).get("mac") or "").strip()
        model = str(device.get("model") or "").strip()
        token = str(device.get("token") or "").strip()
        missing = [name for name, value in (("mac", mac), ("model", model), ("token", token)) if not value]
        if missing:
            raise TesyCloudError(
                f"Device is missing {','.join(missing)} and cannot be controlled. Available keys: {sorted(device.keys())}"
            )

        await asyncio.get_running_loop().run_in_executor(
            None,
            lambda: self._mqtt.publish(
                mac=mac,
                model=model,
                token=token,
                command=command,
                payload=payload,
                request_type=request_type,
            ),
        )

        await self._async_post_app_log(mac=mac, command=command, payload=payload)

    async def _async_post_app_log(self, *, mac: str, command: str, payload: dict[str, Any]) -> None:
        url = f"{TESY_API_BASE}/app-log"
        body = {
            "mac": mac,
            "command": command,
            "payload": payload,
            "userID": self._user_id,
            "userEmail": self._username,
            "userPass": self._password,
            "lang": TESY_LANG,
        }
        headers = {
            "Origin": TESY_ORIGIN,
            "Referer": f"{TESY_ORIGIN}/dashboard",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
        }
        try:
            async with self._session.post(url, json=body, headers=headers, timeout=aiohttp.ClientTimeout(total=15)):
                return
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Tesy app-log POST failed for %s/%s: %s", mac, command, type(err).__name__)

    async def async_set_power(self, device: dict[str, Any], on: bool) -> None:
        await self.async_send_command(device, "onOff", {"status": "on" if on else "off"})

    async def async_set_temperature(self, device: dict[str, Any], temperature: float) -> int:
        if isinstance(temperature, bool) or not CONVECTOR_MIN_TEMPERATURE <= temperature <= CONVECTOR_MAX_TEMPERATURE:
            raise TesyCloudError("Convector target temperature must be between 10 and 30 °C")
        # Home Assistant can convert a Fahrenheit setpoint to a fractional Celsius value.
        target = round(temperature)
        await self.async_send_command(device, "setTemp", {"temp": target})
        return target

    async def async_set_mode(self, device: dict[str, Any], mode: str) -> None:
        await self.async_send_command(device, "setMode", {"name": mode})
