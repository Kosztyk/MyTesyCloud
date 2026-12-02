# MyTESY Cloud 1.2.14b3

This beta corrects differences found while comparing the CN05/CN06 weekly scheduler with MyTESY 3.0 for Android, build 172.

- New intervals accept whole degrees from 10 to 30 °C. Both ends are on half-hour boundaries, with two additional end-of-day values of `23:59` and `24:00`.
- Home Assistant actions reject fractional or boolean weekdays and slot numbers before sending a command. An older interval with a valid native ID and values accepted by b2 stays readable and removable. A fractional temperature in a cloud response can no longer confirm a different whole-degree target.
- The calendar converts event dates to the heater's reported timezone, with the Home Assistant timezone as a fallback. Queries longer than ten weeks include the full weekly series.
- Opening TESY schedules from the sidebar shows the available heaters. A draft belongs to the heater where it was opened.

The app and integration agree on all 336 native slot IDs, including Monday 00:00 as `"1"` and Sunday 23:30 as `"336"`. Both delete the original interval before setting a replacement. The APK helper waits two seconds. Home Assistant checks cloud state between commands and after the write. It excludes the original interval when checking an edit for conflicts, which permits time-preserving edits such as changing only the temperature.

Existing `mytesy` entries upgrade in place. The install ZIP extracts under `/config/` as `custom_components/mytesy/`. Restart Home Assistant to load the beta. Actions written for v1.2.13 used weekdays 1–7. The beta uses 0–6 and derives the slot from day and start time.

The APK comparison and local tests are documented in [VALIDATION.md](VALIDATION.md). Physical testing of this beta on CN06AS firmware 4.79 and hosted release checks are pending.
