# MyTESY Cloud API reference

This reference describes the requests this Home Assistant integration sends to MyTESY.

## HTTPS

Requests use the base URL `https://ad.mytesy.com/rest`. Device, statistics and group GET requests send `userID`, `userEmail`, `userPass` and `lang` (`en`) as query parameters. Group writes and `/app-log` include these fields in the JSON body.

| Request | Payload or parameters | Purpose |
| --- | --- | --- |
| `POST /app-user-login` | JSON with `email` and `password` | Resolve `userID` when it is missing from the config entry. |
| `GET /get-my-devices` | Account query fields | Discover appliances and poll their state. |
| `GET /get-device-power-stat`, `/get-device-temp-stat`, `/get-device-state-stat` | Account query fields plus `mac`, `model` (the device's `model_id`), `timezone` and `activity` | Read power, temperature and state statistics. Polling uses `daily` and falls back to `UTC` when the device has no timezone. |
| `GET /get-my-groups` | Account query fields | Read cloud device groups. |
| `POST /create-group`, `/edit-group`, `/delete-group`, `/add-device-to-group` | Account JSON fields and the supplied group fields | Manage groups through the `mytesy.manage_group` action. |
| `POST /app-log` | Account JSON fields plus `mac`, `command` and `payload` | Send a best-effort activity log after MQTT publishing. |

Group creation requires `name`. Editing and deletion require `id`. Adding a device requires `group_id` and `mac`. The action also forwards `devices` when supplied. See the [HTTP client](../custom_components/mytesy/api.py) and [service handlers](../custom_components/mytesy/__init__.py).

## Convector commands

The integration publishes JSON via MQTT over TLS WebSocket at `mqtt.tesy.com:8083` (path `/`). It uses the `mac`, `model` and `token` from the cloud device record in the topic.

```text
v1/<mac>/request/<model>/<token>/<command>
```

The publisher adds `app_id` to each command's JSON body.

| Command | Example JSON payload |
| --- | --- |
| `onOff` | `{"status":"on"}` or `{"status":"off"}` |
| `setTemp` | `{"temp":22}` (whole degrees Celsius) |
| `setMode` | `{"name":"comfort"}` (`comfort`, `eco` or `sleep`) |
| `setAdaptiveStart`, `setAntiFrost`, `setOpenedWindow`, `setLockDevice`, `setUV`, `setProgramStatus` | `{"status":"on"}` or `{"status":"off"}` |
| `setComfortTemp` | `{"temp":21}` |
| `setEcoTemp` | `{"temp":18,"time":480}` (keeps the device's existing Eco duration) |
| `setTCorrection` | `{"temp":-1}` (temperature offset) |
| `setProgram` | `{"day":1,"from":"08:00","to":"10:00","temp":22,"program_number":1}` |
| `deleteProgram` | `{"program_number":1}` |

The calendar uses ISO weekday numbers (`1` for Monday through `7` for Sunday) and `HH:MM` times. The integration refreshes the device state after sending commands. B15, E32 and HPWH4_11 water heaters are read-only. See [hardware validation](../VALIDATION.md) for confirmed convector models and firmware.
