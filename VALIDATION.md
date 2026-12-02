# Validation

## MyTESY 3.0 app comparison

The CN05/CN06 schedule implementation was compared with MyTESY for Android, package `tesy.me`, version 3.0, build 172. The table describes observable rules and the corresponding Home Assistant behavior. The repository contains the integration’s implementation and tests. The APK and its source maps are excluded.

| Behavior | Android evidence | Home Assistant behavior |
| --- | --- | --- |
| Weekday and slot number | The CN05/CN06 week picker orders its days Monday `0` to Sunday `6`. The device settings helper looks up the command identifier by weekday and start time. All 336 entries in the app lookup match the formula. | Seven days × 48 half-hour starts. Monday 00:00 sends `"1"` and Sunday 23:30 sends `"336"`. The service still accepts the older ISO input shape described in the [README](README.md#schedule-action-compatibility). |
| Temperature and time | The CN05/CN06 program form offers whole-degree targets from 10 to 30 °C and half-hour boundaries. The add form begins at `00:00`–`23:59` and 10 °C, and its final selectable end is `24:00`. | New intervals use these choices. Older identifiable rows can be read and removed. An overnight interval must be split at midnight. |
| Overlap | The app’s program helper allows adjacent intervals and rejects an intersection on the same day. The earlier beta comparison covered 1,224 valid start/end combinations, or 1,498,176 pairs for each same-day and different-day case. | The panel, calendar and action handler allow touching boundaries. During an edit the original row is excluded from the overlap check, so a temperature-only edit is possible. |
| Replacement | The app’s device settings helper deletes the old ID and adds the replacement after two seconds. | Home Assistant waits for fresh cloud confirmation between commands and checks the final row. A failed replacement after deletion is reported to the caller. |
| First interval | The app’s reducer initializes an explicitly `null` program when adding the first row. | A supported online convector can begin an empty schedule. Missing or stale data cannot confirm a write. |
| Program activation | The CN05/CN06 program screen switches between `program` and `heating` with `setMode`. | The climate presets expose both values. The separate Weekly Program entity maps to `programStatus`. |
| Convector ranges | The app’s main target, Comfort and Eco settings offer whole degrees from 10 to 30 °C. The offset selector spans −4 to +4 °C. | The CN05/CN06 entities validate these ranges and send whole-degree settings. An in-range fractional target resulting from a unit conversion is rounded to the native step. |
| Family routing | B15 and E32 use named weekly programs with up to four slots per day. HPWH4_11 uses daily zones with modes and temperatures. FCU slots also include a fan speed. These families use distinct command shapes. | Supported water heaters expose read-only observations. Their temperature, mode and schedule controls are unavailable. |

Home Assistant also adds behavior specific to its calendar. An event’s instant is converted to the heater’s timezone before its weekday and slot are calculated. The configured Home Assistant timezone covers absent or unrecognized device zones. The integration validates start times before looking up a slot. The Android helper’s fallback to slot `1` for an unrecognized start is unsuitable for an automation that might overwrite an existing event.

## Home Assistant runtime check

Home Assistant Core 2026.12.0 loaded the integration with two simulated CN06AS convectors, a B15, an E32, an HPWH4_11 and an unidentified appliance. The convectors had schedule editors and writable controls. The three water heaters reported zero write features, and E32 did not expose a heat level as a temperature. The unidentified appliance had no convector controls.

The runtime check verified all four integration actions (`reset_history`, `set_program_interval`, `delete_program_interval` and `manage_group`), sidebar registration, and config entry unload and reload. Separate checks covered two concurrent editor setups and the frontend becoming available after the integration. These runs used simulated cloud responses.

An upgrade test started with a v1.2.13 registry on disk. A renamed schedule sensor retained its registry entry, entity ID, display name and icon through the v1.2.14 upgrade and another cold start. Two accounts sharing one physical MAC each had their own editor link after unload and reload. The account-specific change applies to the schedule editor. Climate and energy entities retain their per-device IDs.

For v1.2.14, 109 Python regression tests passed locally. Chromium exercised all 336 schedule starts at both 1280 px and 390 px, along with address visibility, card navigation, ambiguous account links, conflicts, deletion and unavailable schedule data.

## Reproducing the regression checks

From the repository root, install the standalone test dependencies and run the checks below. The tests use simulated responses and do not send commands to an appliance.

```sh
python3 -m pip install aiohttp voluptuous playwright
python3 tools/check_repository.py
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components
node --check custom_components/mytesy/www/schedule-editor.js
node --check custom_components/mytesy/www/schedule-entity.js
```

Run `python3 tools/check_schedule_panel.py` to exercise the shipped frontend at desktop and phone widths. It uses a locally installed Google Chrome or Chromium. If neither is installed, run `python3 -m playwright install chromium` first.

To inspect the fixture interactively, serve the repository root with `python3 -m http.server 8000 --bind 127.0.0.1`, then open `http://127.0.0.1:8000/tests/schedule_panel_browser.html`. It loads the shipping panel against simulated Home Assistant entities and records the actions it submits. The cases cover all 336 starts, invalid and overlapping intervals, multi-heater selection, deletion and unavailable schedule data. [Browser fixture](tests/schedule_panel_browser.html)

The Python tests also cover authentication failures, error redaction, water-heater routing, energy entity IDs and cloud/local estimate behavior. The original cumulative `*_energy_estimated` entity and the separate rolling 30-day energy estimate are both covered. The original Home Assistant domain `tesy` requires the [manual migration](README.md#installation) to `mytesy`.

GitHub runs the Python and Chrome tests, package validation, HACS integration validation and Home Assistant Hassfest for each release commit. The publishing workflow uses the validated main-branch commit. [Validation runs](https://github.com/Kosztyk/MyTesyCloud/actions/workflows/validate.yml) · [Publication runs](https://github.com/Kosztyk/MyTesyCloud/actions/workflows/release.yml)

## Hardware evidence

On 2026-10-25 the maintainer reported successful control tests on two TESY CN06AS convectors, both on firmware 4.79. Those tests covered power, temperature and presets. The maintainer subsequently confirmed the convector settings, weekly program switch and schedule add/edit/delete commands on the same hardware. The tested commands are listed in the [README](README.md#tested-hardware).

Those reports predate the corrected weekday and slot mapping. Physical confirmation of the v1.2.14 schedule writes on firmware 4.79 is still open. B15, E32 and HPWH4_11 have no family-specific hardware validation for write operations. The APK comparison establishes the protocol implemented by that build. The device’s recorded response and the actual heater remain separate levels of verification.
