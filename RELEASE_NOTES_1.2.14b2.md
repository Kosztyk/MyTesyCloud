# MyTESY Cloud v1.2.14b2 — scheduling-only beta

Based on v1.2.13 and the MyTESY 3.0 Android application protocol research. This is a test build, not a new hardware-certified stable release.

## Scheduling

- Native Monday 0 through Sunday 6; 336 deterministic half-hour slots and string IDs. Midnight end `24:00` is supported.
- Shared server-side checks for missing or inconsistent schedules, wrong IDs, overlapping intervals and invalid times. Adjacent intervals are permitted.
- Calendar, sidebar panel and actions share a serialized delete/confirm/recreate/confirm edit path. Failure after deletion is explicitly reported; no blind retry or automatic migration of legacy slots.
- Existing schedule automations must use native day values; `program_number` may be omitted and `previous_program_number` identifies an edit.

## Compatibility

The v1.2.13 cloud REST/MQTT implementation and configuration flow are restored. The three experimental communication features introduced in b1 are excluded. Existing `mytesy` config entries and entity unique IDs remain unchanged; old experimental options, if previously saved, are not used. No change to energy counters, history, cloud statistics, group management, reauthentication, sidebar visibility or read-only water-heater safeguards. No proprietary APK/source maps/firmware included. Existing stable release workflow intentionally remains pinned to v1.2.13; this beta is not automatically published.

## Testing

The protocol and regression suite is offline. Real Home Assistant runtime, HACS/Hassfest CI and physical firmware 4.79 schedule tests are required before promotion to stable. See README and VALIDATION.md for limitations and test procedure.
