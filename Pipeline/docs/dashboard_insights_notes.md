# Notes: Pipeline/dashboard_insights.py

**Called by:** `Pipeline/build_dashboard_data.py` (every daily run)
**Tested by:** `tests/test_dashboard_insights.py`
**Added:** 2026-12-22
**Purpose:** Three readings of `study1_daily` for the dashboard: the records board, a plain-English summary of the latest day, and the stress calendar.

---

## In plain English

- **Records.** For seven daily measures, the highest value since 2019, the day it happened, where the latest day ranks among every reported day, and each day the record was broken. Two of them are records nobody wants: the most demand left unserved and the most time with frequency outside 49.9 to 50.05 Hz.
- **Summary.** Four or five sentences about the latest day, built only from that day's report and comparisons with earlier days: the peak and how it compares, the generation mix, any record set that day, time in the frequency band against the past year's average, and demand left unserved.
- **Stress calendar.** One value per day since 2019 for three measures of strain, drawn on the Reliability tab as a stripe per day and a row per year.

## Outputs

| Key | In | Contents |
|---|---|---|
| `records` | `overview.json` | per measure: `value`, `date`, `latest`, `rank` (1 = the record, ties share the better rank), `days` (days with a figure), `steps` (`date` and `value` of every day the record rose) |
| `summary` | `overview.json` | `date`, `sentences` (the UI shows the first one brighter as the lead) and `curve`, the day's 96 fifteen-minute SCADA demand readings drawn beside it (null when SCADA has no rows for the day) |
| `calendar` | `reliability.json` | columnar `date`, `demandPct`, `outband`, `shortage`, from 2019-01-01 |

## Decisions worth knowing

- **Everything starts on 2019-01-01.** The dataset opens on 2018-12-31; one extra day only made the records' first label read "Dec 18".
- **`demandPct` is a share of that calendar year's highest peak.** A trailing 365-day maximum was tried first. Because the data starts on 2018-12-31, the window was short all through 2019 and nearly every 2019 day looked close to its peak (105 days at 97% or more, against 4 to 21 in every other year). Against the year's own peak, those counts are comparable. The current year is measured against its highest peak so far.
- **A 0 MW peak is a gap, not a calm day.** 2020-03-24 reports 0 MW in the source; it is left blank in the calendar. It cannot affect a maximum, so the records are unchanged by it.
- **"The highest of any December day on record" needs an earlier December.** Without that rule every day of the first year would have been a month record (caught by a test).
- **"The highest since ..." is said only when that day is at least 60 days back**, so the summary does not report "highest since last Tuesday".
- **The peak time is approximate.** It comes from the 15-minute SCADA demand, whose highest slot is a little below the report's peak (2,50,217 MW against 2,50,747 MW on 21 Dec 2026), so the sentence says "around 10:15". A SCADA day can be missing, in which case the time is left out.
- **Wording.** "Wind, solar and other renewables" is NLDC's RES (it includes small hydro and biomass), so the summary does not call it "solar and wind". Large hydro is reported separately.

## Calendar thresholds (UI)

The count beside each year uses a stated threshold, picked near the top 10% of days: peak at 97% or more of the year's peak, frequency out of band 35% of the day or more, and 20 MU or more unserved. The colour scales run 75 to 100%, 10 to 45%, and 0 to 60 MU (square root, so small shortfalls show).
