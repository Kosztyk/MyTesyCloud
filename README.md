# MyTESY Cloud for Home Assistant

Control TESY cloud convectors and manage their weekly programs from Home Assistant. The integration also monitors supported B15 and E32 water heaters and HPWH4_11 heat pump water heaters. It polls MyTESY for device state and sends supported convector commands over MQTT-over-WebSocket. [API reference](reference/README.md)

<img width="1200" height="630" alt="mytesy" src="https://github.com/user-attachments/assets/b830e541-2b22-44d6-8575-e99e18ba18ca" />

## Weekly schedules in v1.2.14

Open **TESY schedules** from the Home Assistant administrator sidebar. Each convector has a card with a heater illustration and its device name. Select **Open schedule** to see that heater’s reported weekly timetable. The cards include the reported model where available. A recognized living room gets a sofa icon, a bedroom gets a bed icon, and other rooms get a neutral heater card. The picker uses the Home Assistant area or device name, including **Sufragerie** and **Dormitor**. Cards sit side by side on larger screens and stack on phones. Turn on **Show MAC addresses** to distinguish heaters with similar names. Opening a device’s **Schedule editor** entity takes you directly to its timetable.

![Weekly schedules showing Living and Dormitor CN06AS heater cards with sofa and bed icons and an Open schedule button on each card.](docs/heater-picker.webp)

- A new interval starts with the current weekday, `00:00`–`23:59` and 10 °C, as in the Android app. Set the weekday, start, end and target temperature for the interval you want to add. Start on the hour or half-hour and set a whole-degree target between 10 and 30 °C. End later the same day on a half-hour boundary, at `23:59` or at `24:00`. Split overnight intervals at midnight. Adjacent intervals can share a boundary.
- To change an interval, select **Edit** beside its current time. MyTESY uses separate commands to delete and recreate an interval. Home Assistant checks the cloud after each command. If the editor reports that it deleted the original interval but could not confirm the replacement, inspect that day in MyTESY before trying again.
- The **Show TESY schedules in sidebar** switch controls the navigation entry. To activate the weekly timetable as in the Android app, select the climate preset **program**. Select **heating** to return to regular heating. The separate **Weekly Program** switch reports and changes the device’s `programStatus` flag. A missing flag appears as **Status unavailable**. A supported, online heater with an explicitly empty program can accept its first interval. A failed cloud update, a missing program field or inconsistent slot identifiers keep editing unavailable.
- The calendar interprets events in the heater’s reported timezone, with the Home Assistant timezone as a fallback. The panel, calendar and actions use the same interval validation.

Existing `mytesy` configuration entries upgrade in place. In HACS, update **MyTESY Cloud Convector** and restart Home Assistant. For older `tesy` installations, see the [domain migration steps](#installation). For scripts and automations, see [schedule action compatibility](#schedule-action-compatibility). [Release notes](RELEASE_NOTES_1.2.14.md) · [Validation](VALIDATION.md)

If two accounts share a heater, each account has its own schedule editor. Existing editor entity IDs, custom names and icons carry over on upgrade. Climate and energy entities still identify the physical heater by MAC.

### Schedule action compatibility

For new calls to `mytesy.set_program_interval`, use `native_day`. Monday is `0` and Sunday is `6`. Home Assistant calculates the native slot from the weekday and start time. For example, this creates Monday 08:00–10:00 at 22 °C. Replace the example MAC address with your heater’s address.

```yaml
action: mytesy.set_program_interval
data:
  mac: "00:11:22:33:44:55"
  native_day: 0
  from: "08:00"
  to: "10:00"
  temp: 22
```

| Existing automation | How v1.2.14 interprets the call |
| --- | --- |
| v1.2.13 `day` and `program_number` on a create | `day` is ISO Monday `1` through Sunday `7`. `0` is also accepted for Monday. The supplied slot must match the weekday and start time. To migrate an arbitrary slot number, use `native_day` and omit `program_number`. |
| v1.2.14 beta `day` without `program_number`, or `day` with `previous_program_number` | `day` keeps its beta meaning, Monday `0` through Sunday `6`. |
| v1.2.14 beta `day` with `program_number` on a create | Rename `day` to `native_day` to keep the beta’s weekday numbering. |

Use one weekday field per call. To edit an existing interval, pass its current slot as `previous_program_number`. Turning on **Show MAC addresses** gives the `mac` for the action. If two accounts contain the same MAC, supply the relevant `entry_id`. [Slot mapping and command payloads](reference/README.md#weekly-programming)

## Appliance support

| Appliance | Home Assistant support |
| --- | --- |
| CN05/CN06 cloud convectors | Climate controls, device settings, weekly schedules, calendar, sensors and diagnostics as available for the model. |
| B15, E32, HPWH4_11 | Read-only temperatures, operating states and model-specific diagnostics where reported. E32 heat levels are shown as levels. Use the MyTESY app for control. |
| FCU, legacy or unidentified models | The integration reserves CN05/CN06 control commands and weekly schedule writes for recognized CN05/CN06 devices. |

If you own one of the water-heater families and can validate its controls, include the family, exact model and firmware when reporting the result. [Issue tracker](https://github.com/Kosztyk/MyTesyCloud/issues)

## Tested hardware

The maintainer tested these controls on **two physical TESY CN06AS convectors, firmware 4.79**, with earlier integration releases.

| Convector feature | Cloud command | Confirmation |
| --- | --- | --- |
| Power on/off | `onOff` | Maintainer-reported CN06AS test |
| Target temperature | `setTemp` | Maintainer-reported CN06AS test |
| Comfort, Eco and Sleep presets | `setMode` | Maintainer-reported CN06AS test |
| Adaptive Start | `setAdaptiveStart` | Maintainer-reported CN06AS test |
| Anti-Frost | `setAntiFrost` | Maintainer-reported CN06AS test |
| Open Window Detection | `setOpenedWindow` | Maintainer-reported CN06AS test |
| Child Lock | `setLockDevice` | Maintainer-reported CN06AS test |
| UV | `setUV` | Maintainer-reported CN06AS test |
| Weekly Program enable/disable | `setProgramStatus` | Maintainer-reported CN06AS test |
| Comfort, Eco and correction settings | `setComfortTemp`, `setEcoTemp`, `setTCorrection` | Maintainer-reported CN06AS test |
| Weekly schedule add, modify, delete | `setProgram`, `deleteProgram` | Maintainer-reported CN06AS test |

The maintainer’s hardware tests predate the v1.2.14 slot and weekday corrections. The current schedule protocol was compared with MyTESY 3.0 Android build 172 and exercised with simulated cloud responses. Physical confirmation of the revised writes is still open. [Validation details](VALIDATION.md)

## Features

Per device (per MAC address), the integration creates:

- **CN05/CN06 climate entity** with power, 10–30 °C whole-degree targets and `comfort`, `eco`, `sleep`, `program` and `heating` presets
  - Current temperature (`state.current_temp`)
  - Target temperature / setpoint (`state.temp`)
  - HVAC mode derived from `state.status` and `state.heating`, with stale active-state handling
  - HVAC action (`heating`/`idle`/`off`) derived from the power state and `state.heating`

- **Sensors** (read-only)
  - Heater power (`state.watt`)
  - Mode (`state.mode`)
  - Program status (`state.programStatus`)
  - Time remaining (minutes) (`state.timeRemaining`)
  - Mode time (minutes) (`state.modeTime`)
  - Temperature correction (`state.TCorrection`, adjustable from −4 to +4 °C on supported convectors)
  - Comfort temperature (`state.comfortTemp.temp`)
  - Eco temperature (`state.ecoTemp.temp`)
  - Eco time (minutes) (`state.ecoTemp.time`)
  - Sleep time (minutes) (`state.sleepMode.time`)
  - Delayed start time (minutes) (`state.delayedStart.time`)
  - Delayed start temperature (`state.delayedStart.temp`)
  - Firmware version (diagnostic)
  - Wi‑Fi SSID (diagnostic)
  - Reported WAN IP (diagnostic)
  - Device timezone (diagnostic)
  - **Energy (estimated)** (kWh): original cumulative `total_increasing` sensor with stable `<MAC>_energy_estimated` unique ID; preserves the per-device estimate where the original entity can be restored. It is not a calibrated meter.
  - **Energy (estimated, last 30 days)** (kWh): separate informational rolling estimate which can decrease as older history leaves its window.
  - Native cloud power/temperature/state statistics and device profile sensors where supported; not guaranteed to return complete historical data.
  - **Power On Time (last 30 days)** (hours; regular sensor)
  - **Heating Time (last 30 days)** (hours; regular sensor)

- **Binary sensors** (read-only)
  - Device on (derived from `state.status` and `state.heating`, with stale active-state handling)
  - Heating active (`state.heating`, with stale active-state handling)
  - Open window detected (`state.openedWindow`)
  - Anti‑frost enabled (`state.antiFrost`)
  - Device locked (`state.lockedDevice`)
  - UV enabled (`state.uv`)
  - Adaptive start enabled (`state.adaptiveStart`)
  - Has internet (diagnostic; inferred from cloud-state freshness and idle presence, with the raw `hasInternet` value exposed as an attribute)
  - Waiting for connection (diagnostic) (`waitingForConnection`)

The **TESY Cloud Device Groups** sensor shows the groups in the selected MyTESY account. `mytesy.manage_group` creates, edits and deletes groups or adds a device. Home Assistant requests the updated group list after a successful change. [Group operations](reference/README.md#https)

## Requirements

- A working MyTESY account and devices already added in the MyTESY app/portal.
- Home Assistant with support for custom components.
- Internet access from Home Assistant to the MyTESY endpoint (currently uses `https://ad.mytesy.com/rest/get-my-devices`).

## HACS installation

In **HACS**, search for **MyTESY Cloud Convector** in the default catalog and download it. Restart Home Assistant, then add **MyTESY Cloud** under **Settings → Devices & services → Add integration**.

## Installation

1. Copy the `mytesy` integration folder into Home Assistant:

   - Target path: `/config/custom_components/mytesy/`
   - You should have files like:
     - `/config/custom_components/mytesy/manifest.json`
     - `/config/custom_components/mytesy/__init__.py`
     - `/config/custom_components/mytesy/api.py`
     - `/config/custom_components/mytesy/climate.py`
     - `/config/custom_components/mytesy/sensor.py`
     - `/config/custom_components/mytesy/binary_sensor.py`

2. Restart Home Assistant.

**Important: migration from the previous `tesy` integration domain.**

This release uses the unique Home Assistant domain **`mytesy`**, avoiding a collision with the separate local TESY integration [`krasnoukhov/homeassistant-tesy`](https://github.com/krasnoukhov/homeassistant-tesy). Because Home Assistant identifies integrations by domain, upgrading an old `tesy` configuration entry in place **is not supported**. Follow these steps:

1. **Back up Home Assistant before making changes.** Record your existing entity IDs, Energy dashboard selections, utility meters, automation references and statistics. Back up your `.storage` history if energy continuity matters.
2. In **Settings → Devices & services**, remove only your *previous MyTESY Cloud* config entry under the old domain. Do not remove the separate local TESY integration if you use it.
3. If the old `/config/custom_components/tesy/` directory contains **this cloud project**, remove the old directory (after backing it up). If it belongs to the separate local TESY integration, **leave it intact**. Remove obsolete `/config/custom_components/tesy_cloud/` copies of this project if present.
4. Install the new `/config/custom_components/mytesy/` directory, restart Home Assistant and **Add integration → MyTESY Cloud** using your existing account credentials. You can omit the user ID if TESY login returns it automatically.
5. Review created entity IDs and reconnect dashboards, automations and Energy dashboard sources as needed. Entity IDs, Recorder statistics IDs and integration-local energy-history storage **may not be carried over** to the new domain/config entry. This build does not silently rewrite old statistics or guarantee an energy-history migration. Retain backups and historical Recorder data until you verify the new entities.

You can install both unrelated integrations together afterward: `custom_components/tesy` for local TESY water heaters and `custom_components/mytesy` for this cloud integration.

## Setup (UI)

1. Go to:
   - **Settings → Devices & Services → Add Integration**
2. Search for:
   - **MyTESY Cloud**
3. Fill in:
   - **E-mail**: your MyTESY login
   - **Password**: your MyTESY password
   - **User ID** (optional): MyTESY normally returns this at sign-in. If automatic lookup fails, use the steps below.

After submitting, Home Assistant will create entities for each device returned by the MyTESY API.

## How to obtain the `user_id` from `https://v4.mytesy.com/`

MyTESY v4 uses the `userID` query parameter in its API calls. The most reliable way to get it is via your browser’s Developer Tools:

1. Open the portal in your browser: `https://v4.mytesy.com/`
2. Log in with your MyTESY account.
3. Open Developer Tools:
   - Chrome/Edge: `F12` → **Network**
   - Firefox: `F12` → **Network**
4. In **Network**, use the filter box and type:
   - `get-my-devices`
   - or `ad.mytesy.com`
5. Reload the page (or navigate to the dashboard) so the request appears.
6. Click the request that looks like:
   - `.../rest/get-my-devices?...`
7. In the request details, find **Query String Parameters** and copy:
   - `userID=<THIS VALUE>`

That value is what Home Assistant expects as **User ID** in the config flow.

<img width="1339" height="617" alt="Screenshot 2026-01-10 at 22 23 12" src="https://github.com/user-attachments/assets/8802a52f-ed13-494e-bba0-d107d2daaa50" />


Tip: If you don’t see anything in Network, ensure “Preserve log” is enabled and reload once.

## Troubleshooting

- **Auth failed / error=1**
  - One of: `user_id`, `username`, `password` is wrong.
  - Re-check the `userID` value from the v4 portal and retry.

- **No devices returned**
  - Confirm your devices appear in the MyTESY app/portal first.
  - Confirm Home Assistant can reach `ad.mytesy.com` over HTTPS.

- **Setup fails after updating files**
  - Restart Home Assistant fully (not only “Reload”).
  - If the panel still shows the old layout, reload the Home Assistant frontend after the restart.

## Security notes

- Your credentials are stored in the Home Assistant config entry.
- Consider restricting Home Assistant backups and access to your configuration.

## Disclaimer

This is an **unofficial** integration and is not affiliated with TESY.
API behavior may change without notice.

## Publication validation

HACS, Hassfest and packaging checks are run by GitHub Actions. These do not test commands against a live TESY device. See [VALIDATION.md](VALIDATION.md).

## Estimated energy compatibility and domain migration

The original cumulative **Energy (estimated)** sensor retains its original unique ID (`<MAC>_energy_estimated`), `total_increasing` state class, and calculation logic. The separate 30-day rolling estimate is informational only. Cloud-derived estimates are used only when a usable cumulative cloud series is available; missing cloud data falls back to the local estimate.

**Warning:** The mandatory integration-domain rename from `tesy` to `mytesy` changes how Home Assistant associates config entries, devices, and entity registry entries. Identical per-device unique-ID suffixes **do not guarantee retention of the original entity IDs, Recorder statistics IDs or persisted integration history** when you remove and re-add the integration. A full Home Assistant backup and manual Energy dashboard/automation review are essential before migrating. This release does not automatically merge old entity history into the new domain.

## License

[MIT License](LICENSE.txt) · [Original Romanian translation](docs/licenta-originala-ro.md)
