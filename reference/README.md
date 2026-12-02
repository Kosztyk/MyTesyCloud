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

Group creation requires `name`. Editing and deletion require `id`. Adding a device requires `group_id` and `mac`. An edit accepts `name`, `devices`, or both. For a partial edit the integration first reads the selected group and preserves the omitted value. An explicit `devices: []` clears membership, while an unknown group or unavailable membership prevents a partial edit. After a successful change, the integration refreshes the group list through `/get-my-groups`. See the [HTTP client](../custom_components/mytesy/api.py) and [service handlers](../custom_components/mytesy/__init__.py).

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
| `setMode` | `{"name":"comfort"}` (`comfort`, `eco`, `sleep`, `program` or `heating`) |
| `setAdaptiveStart`, `setAntiFrost`, `setOpenedWindow`, `setLockDevice`, `setUV`, `setProgramStatus` | `{"status":"on"}` or `{"status":"off"}` |
| `setComfortTemp` | `{"temp":21}` |
| `setEcoTemp` | `{"temp":18,"time":480}` (keeps the device's existing Eco duration) |
| `setTCorrection` | `{"temp":-1}` (temperature offset) |
| `setProgram` | `{"day":0,"from":"08:00","to":"10:00","temp":22,"program_number":"17"}` |
| `deleteProgram` | `{"program_number":"17"}` |

The CN05/CN06 target, Comfort and Eco controls send whole-degree setpoints from 10 to 30 °C. Home Assistant can supply a fractional Celsius value after unit conversion. Within bounds, the control rounds it to the nearest native degree. Schedule actions require an exact whole-degree target. The temperature correction accepts −4 to +4 °C. The app activates its weekly timetable with `setMode` and `name: program` and returns to regular operation with `name: heating`. The Home Assistant climate presets use these commands. The Weekly Program switch writes the independent `setProgramStatus` setting.

## Weekly programming

The table above shows the MQTT payload. A Home Assistant action takes `native_day`; the message sent to the heater contains `day`. For CN05/CN06, the first day of the week is Monday `0` and the last is Sunday `6`. For a given start time, the identifier is `day * 48 + minutes_since_midnight // 30 + 1`. The command sends the result as a string.

| Native day | Start | `program_number` |
| --- | --- | --- |
| Monday `0` | `00:00` | `"1"` |
| Monday `0` | `08:00` | `"17"` |
| Tuesday `1` | `00:00` | `"49"` |
| Sunday `6` | `23:30` | `"336"` |

The first daily start is `00:00`, the last `23:30`. End times are on a later half-hour boundary or at `23:59` or `24:00`. New interval targets are whole degrees from 10 to 30 °C. A reported row with an identifiable native ID and an older accepted end time or temperature can still be displayed and removed.

For an edit, the shared scheduler refreshes the schedule, checks for overlap while excluding the original row, publishes `deleteProgram` and polls for removal. After confirmation it checks for a new conflict, publishes `setProgram` with the derived slot and polls for the exact interval. The cloud could accept the delete and reject the replacement. The caller receives a partial-operation error in that case and can inspect the timetable before taking further action. [Action input compatibility](../README.md#schedule-action-compatibility)

### Family-specific formats

MyTESY 3.0 uses different weekly messages for other appliances. B15 programs contain temperature time slots, E32 uses heat levels, and HPWH4_11 uses day zones with operating modes. The integration’s CN05/CN06 `setProgram` and `deleteProgram` examples apply to convectors. The B15, E32 and HPWH4_11 entities are read-only. [Model and firmware validation](../VALIDATION.md#hardware-evidence)

### Comparison source

The attached Android build 172 supplied the weekday order, temperature choices, time choices, fixed ID lookup and edit sequence. All 336 lookup entries match the formula above. The implementation and this reference describe those results independently of the vendor source. [Validation details](../VALIDATION.md)
