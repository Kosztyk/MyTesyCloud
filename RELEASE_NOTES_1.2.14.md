# MyTESY Cloud v1.2.14

Open **TESY schedules** in the Home Assistant sidebar to choose a convector by its illustrated card. The layout stacks on phones. **Show MAC addresses** helps identify heaters with similar names. **Open schedule** takes you to the selected heater’s reported weekly timetable.

When two MyTESY accounts share a heater, each account has its own schedule card. Existing editor entity IDs and user customizations carry over on upgrade.

## Weekly programming

- The CN05/CN06 editor uses the MyTESY 3.0 weekday and slot map. There are 48 half-hour starts each day and 336 slots per week. Monday at 00:00 is slot `1` and Sunday at 23:30 is `336`.
- Schedule targets are whole degrees from 10 to 30 °C. Ends can fall on half-hour boundaries, at `23:59` or at `24:00`. Intervals can touch. An overlapping interval is rejected before publishing.
- Calendar events follow the heater’s timezone and recur across the requested date range. Edits use the original slot, and Home Assistant checks cloud state after deletion and after the replacement. If the replacement is unconfirmed, check the device timetable before retrying.
- For a new `mytesy.set_program_interval` automation, use `native_day` (Monday `0` to Sunday `6`) and omit `program_number`. Stable v1.2.13 calls supplying both `day` and `program_number` keep ISO weekdays and require a matching native slot. Beta users who supplied both fields on a create should rename `day` to `native_day`. [Migration examples](https://github.com/Kosztyk/MyTesyCloud/blob/v1.2.14/README.md#schedule-action-compatibility)

## Device controls and state

- Use the **program** climate preset to run the weekly timetable and **heating** to leave that mode, matching the Android app. The separate **Weekly Program** switch reads and writes `programStatus`. A connected CN05/CN06 with a reported empty program can accept its first interval.
- CN05/CN06 target, Comfort and Eco temperatures use 10–30 °C in whole degrees. The correction range is −4 to +4 °C. In preset mode the climate entity shows the active target reported by the appliance. Only recognized CN05/CN06 devices receive convector commands.
- Climate and water-heater temperature reporting uses Home Assistant’s native temperature properties on supported versions, with a fallback for older versions. B15/E32 read-only entities recognize the Eco modes. E32 reports heat levels separately from temperatures. HPWH4_11 recognizes vacation and program operation.
- A group rename preserves its devices, and a membership edit preserves its name. The groups sensor refreshes after a successful change. MQTT connections use distinct client IDs for concurrent commands and detect premature disconnection.

## Updating

Update **MyTESY Cloud Convector** in HACS and restart Home Assistant. Existing `mytesy` entries upgrade in place. If you have the older `tesy` integration domain, follow the [domain migration instructions](https://github.com/Kosztyk/MyTesyCloud/blob/v1.2.14/README.md#installation).

The CN05/CN06 schedule rules were checked against Android build 172. Integration setup, the sidebar, all four action registrations and unload/reload were checked in Home Assistant Core 2026.12.0 with two simulated CN06AS devices. Historical hardware tests cover two CN06AS convectors on firmware 4.79. Physical confirmation of the revised v1.2.14 scheduling payloads is still open. B15, E32 and HPWH4_11 water heaters support read-only monitoring. [Validation](https://github.com/Kosztyk/MyTesyCloud/blob/v1.2.14/VALIDATION.md)
