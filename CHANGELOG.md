# Changelog

## 1.2.14 — Heater cards and native weekly schedules

- Select a convector by its illustrated device card, open its weekly editor and reveal its MAC address when needed. The picker adapts to phone and desktop layouts.
- Register the schedule panel when the frontend starts late and register its routes once when multiple accounts load together.
- Match the CN05/CN06 Android timetable’s weekday ordering, 336 half-hour start slots, whole-degree targets and end-of-day options. Calendar and action writes share conflict checks and cloud read-back.
- Use `native_day` for new automations. Stable v1.2.13 `day` plus `program_number` calls preserve ISO weekday interpretation when the supplied slot matches. See the [migration table](README.md#schedule-action-compatibility).
- Match the app’s `program` and `heating` climate presets, target/Comfort/Eco ranges and calibration limits. Limit convector writes to recognized CN05/CN06 devices and correct model-specific read-only water-heater reporting.
- Display the active profile’s target temperature in preset mode and the saved manual setpoint in heating mode.
- Allow the first interval on an online supported convector with a reported empty program. Preserve omitted group fields during edits, refresh the groups sensor after changes and handle overlapping MQTT connections independently.

## 1.2.14b3 — Weekly scheduler compatibility fixes

- Match the convector editor's whole-degree 10–30 °C range and end-time choices. Preserve older readings during display, conflict checks and cloud read-back.
- Validate action numbers before conversion so fractional weekdays and slot IDs cannot target another interval.
- Use the heater's timezone for calendar reads and writes, and expand weekly events across the requested date range.
- Show heater links when opening the sidebar and discard a form when switching heaters.

## 1.2.14b2 — Native weekly scheduling (beta)

- Correct weekday numbering and all 336 deterministic schedule identifiers; support midnight endings, detect overlaps and unify calendar/panel/service validation.
- Serialize schedule writes per device, confirm deletion and recreation with read-back, and report unconfirmed or partially completed edits explicitly.
- Restore the v1.2.13 cloud REST and MQTT communication, config flow, and sensor/history behavior. Experimental transport work from b1 is not included.
- Preserve the integration domain, entity identities, historical energy data, and water-heater read-only policy.
- Add offline scheduling and cloud-only regression tests. Revised schedule payloads remain unverified on hardware.

## 1.2.13 — Read-only water heaters and credential-safe errors

- Keep B15, E32 and HPWH4_11 water-heater entities read-only: remove supported control features and all entity write methods. Block water-heater commands in the shared API, including schedule-service calls, and omit editable calendars/schedule links for those devices.
- Announce the monitoring-only scope and invite model/firmware-specific hardware validation before enabling control for any water-heater family.
- Report HTTP errors using only their status. Suppress credential-bearing exception chains for device, statistics, group and authentication requests; never echo response bodies or raw app-log request errors.
- Add regression coverage for failure tracebacks, reauthentication, water-heater observations and blocked commands while preserving confirmed convector controls.

## 1.2.11 — Unique `mytesy` domain and schedule corrections

- Install exclusively in `custom_components/mytesy`; all integration services, scheduler frontend URLs, entity registration and tests use domain `mytesy`.
- Document the required re-add for existing `tesy` installations.

- Correct missing TESY program state handling and simplify schedule editor UI.

## v1.2.10 — TESY schedules sidebar visibility

A dedicated switch on every convector device controls only whether **TESY schedules** is shown in Home Assistant’s left navigation. It does not modify the heater weekly program. Sidebar visibility is saved and survives Home Assistant restarts. The mistaken schedule on/off switch inside the editor has been removed. Existing entities and energy sensor unique IDs are unchanged.

## 1.2.9
- Left-panel schedule enable/disable switch using Home Assistant switch service, with cloud-state feedback.
- Ensure weekly program switch exists even when programStatus is initially null.

## 1.2.7 — Schedule editor sensor setup fix
- Remove invalid CONFIG category from the Schedule editor sensor to restore its availability.
- Preserve schedule editor and energy sensor unique IDs.

## 1.2.6
- Place Schedule editor in the HA Configuration category and show the TESY schedules sidebar panel. Preserve entity identity.

## 1.2.2-preview — read-only device and program inspection

- Add program snapshot diagnostic sensor and model profile diagnostic sensor.
- Preserve existing cumulative energy entity names, IDs and estimated semantics.
- Document unimplemented full scheduling/editor, groups and non-convector control.


## v1.2.12 — HACS review corrections

- Preserve all existing writable controls and document the maintainer-confirmed CN06AS 4.79 convector command testing.
- Fix multi-account service selection, `_editor` KeyError, service lifetime, last-entry cleanup and scheduler frontend unload.
- Convert persistent login rejection to Home Assistant reauthentication, with a password recovery UI.
- Add service/auth regression tests while preserving existing energy entities.


## 1.2.0 — TESY cloud statistics and settings preview

# v1.2.0 — MyTESY native statistics and advanced convector settings (preview)

- Preserve v1.1.6 original `*_energy_estimated` identity, cumulative logic, and persistence.
- Add optional daily native TESY power, temperature and state statistics (separate entities, never substituted for energy).
- Add model/state gated switches for adaptive start, antifrost, open window, child lock, UV and weekly-program toggle.
- Add comfort, eco and temperature correction number entities where reported by device.
- Existing cloud controls remain intact.

**Not yet supported:** Program editing/calendar, device groups, multi-model water heaters and heat pumps. Their protocol differences need real hardware verification before safe device control.

**Caution:** These new write controls have not been tested on physical TESY hardware. Native stats request payload formats must also be validated against live responses.



## 1.1.6 — Restore original energy sensor identity

- Restore the original cumulative Energy (estimated) unique ID, display name, total_increasing metadata, and RestoreEntity behavior.
- Move rolling 30-day estimate to a separate sensor with a new unique ID.
- Keep climate-state and history fixes from recent versions.
- Document entity registry and domain migration limitations.

## 1.1.5 — Energy statistics correction

- Preserve the rolling 30-day estimate as informational, without energy measurement state class.
- Add a persisted cumulative estimated energy sensor with total_increasing statistics.
- Avoid estimating consumption across long cloud polling gaps.
- Add coverage of accumulation, restart persistence, reset and metadata.


## 1.1.4 — Climate heating-state regression fix

- Keep Home Assistant climate mode on HEAT when TESY reports the device powered on, even if the cloud state timestamp is old.
- Separate device power mode from heating-element activity; idle heating must not be interpreted as switched off.
- Prefer explicit device `status` over contradictory `heating` state.
- Add focused regression tests for stale state, idle, off, and missing status.
- No changes to cloud authentication, device commands, or entity identifiers.


## 1.1.3 — Hardware validation and accurate documentation

- Document maintainer-confirmed power, temperature and mode control tests on two TESY CN06AS heaters, both reporting firmware 4.79.
- Separate successful real-hardware validation from the scope of automated checks.
- Remove the nonexistent date/time sensor from the README.
- Describe energy as a regular rolling 30-day estimate and include both runtime sensors.
- Correct the config-flow description in `strings.json` and `translations/en.json` to reflect climate controls.
- No runtime protocol, control or sensor changes.

## 1.1.2 — English fallback translation fix

- Add `translations/en.json` matching `strings.json` as Frenck requested in HACS #12458.
- Require and verify English translation in automated packaging checks.
- No runtime protocol, control or sensor changes.

## 1.1.1 — HACS publishing readiness

- Correct the component installation folder to `custom_components/tesy`, matching the existing Home Assistant domain `tesy`.
- Add HACS and Hassfest validation workflows and release automation.
- Add HACS metadata, maintainer and issue tracker details.
- Correct README's obsolete read-only description and installation paths.
- Preserve the original Romanian MIT translation under docs while making GitHub recognise the standard MIT license.
- Move the 9 MB bundled JavaScript reference file outside the installable integration.

TESY authentication, climate control, MQTT protocol and sensor implementations are unchanged.

## 1.2.5
- Built-in TESY visual weekly timetable via clickable Schedule editor sensor.
- Auto-discover userID from MyTESY login for newly configured installations.
