# Notes: ML/Study2/past_night_charging.py

**Runs:** by hand, about 5 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`, `Dataset/weather_daily.csv`
**Tests:** `tests/test_past_night_charging.py`
**Added:** 2026-12-24

---

## In plain English

Grid-India has published storage charging only since June 2026, but charging was inside demand before that. Storage that charges at night fills in the usual dip in night demand. This script learns the usual dip from November 2024 to October 2025, then reads a missing dip afterwards as charging. It suggests storage was already charging at night last winter, roughly 1.5 to 3.7 GW in December, February and March.

So the second daily cycle seen in December 2026 is probably not new, though it is probably larger.

## Results (GW of extra demand at 01:30 to 03:45, against 00:00 to 00:30)

| Month | Three versions of the estimate | Published |
|---|---|---|
| November 2025 | -0.3 to 1.2 | not published |
| December 2025 | 1.5 to 2.5 | not published |
| January 2026 | 0.5 to 0.8 | not published |
| February 2026 | 2.2 to 3.7 | not published |
| March 2026 | 1.9 to 3.4 | not published |
| April 2026 | 0.8 to 1.8 | not published |
| October 2026 | 0.4 to 0.6 | 0.7 |
| November 2026 | 1.0 to 1.7 | 1.9 |
| December 2026 (22 days) | 2.9 to 3.5 | 3.8 |

**Check:** nothing after October 2025 is used for learning. Over June to December 2026, where the truth is published, the typical monthly miss is 0.6 to 0.7 GW, and the rise in November and December is found.

## Limits

- It is an estimate from the shape of demand, not a measurement. Farm pumping, heating or night-time industry would look the same, and April's 0.8 to 1.8 GW, when little night charging would be expected, may be one of these.
- January is within the usual miss, so it shows nothing either way.
- One training year. Any night charging in winter 2024-25 is taken as normal, so the figures are the increase since then.
- The level is measured against midnight, so charging that already runs at midnight is missed.

## How to say it in the paper

"Night demand shapes suggest", never "storage charged". Do not call the second cycle new.
