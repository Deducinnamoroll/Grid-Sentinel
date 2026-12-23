# Notes: Scrapings/fetch_gridindia_forecast.py

**Runs:** on the user's PC, from `Scrapings/local_download.py` (the scheduler task, twice a day), since 2026-12-23. It was first in `.github/workflows/daily_scrape.yml`, but on its first CI run the API "did not answer": GitHub's runners cannot reach grid-india.in, the same reason the PSP downloads run locally. The PC commits the CSV with the raw files; CI then publishes it.
**Writes:** `Dataset/gridindia_forecast_error_daily.csv`
**Source:** Grid-India's [daily demand forecast error notes](https://grid-india.in/en/operations/demand-forecast-error-daily), published under IEGC 2023 clause 31.2(i)
**Added:** 2026-12-23

---

## In plain English

The grid operator makes its own forecast of each day's demand and publishes how far off it was. This script collects those published errors so our forecast can be judged against the professionals', not just against naive baselines.

## The file

One row per day from 2023-10-01 (1,130 notes as of December 2026, a few days missing):

| Column | Meaning |
|---|---|
| `date` | the day the forecast was for |
| `measure` | `peak` up to 2026-01-13: the demand error is on the day's peak. `demand_met` from 2026-01-14: a MAPE over the day's time blocks |
| `da_demand_err_pct`, `rt_demand_err_pct` | absolute error of the day-ahead and real-time forecasts of demand (%) |
| `da_energy_err_pct`, `rt_energy_err_pct` | the same for the day's energy consumption (%) |
| `file` | the note's path on Grid-India's file server, so a note is never read twice |

Only the `peak` rows compare directly with our forecast, which predicts the day's peak. The `demand_met` rows measure error across the whole day's demand curve, a different thing; keep them apart.

## What the comparison shows

From `ML/Study1/backtest.py` part 3: on the 738 days from 2024-01-01 to 2026-01-13 that have a published peak error, a model frozen at the end of 2022 (the live model's method, trained on 2019 to 2022) and the operator's day-ahead forecast:

| Forecast | Mean error | Median |
|---|---|---|
| NLDC day-ahead, as published | 2.38% | 1.90% |
| Ours, two days ahead | 2.25% | 1.75% |

Ours was closer on 55% of days. Two caveats cut in opposite directions: NLDC's forecast is made a day later than ours, with more information, which favours NLDC; and NLDC's error is self-reported, with no published definition beyond "MAPE", so the two may not be computed in exactly the same way. The fair reading is that a simple model on public data is on par with the operator's day-ahead forecast of the peak, not that it beats it.

Our live log (from July 2026) has no overlap with the `peak` rows, so there is no live comparison.

## Decisions worth knowing

- **Files are listed through the site's own API** (`webapi.grid-india.in`, the calls its pages make) and downloaded from `webcdn.grid-india.in`. The certificate chain is incomplete, so requests are made with verification off, as in `download_psp_new.py`.
- **Week-ahead forecasts were tried and left out.** Grid-India also publishes week-ahead charts as PDFs, but 178 of 252 had no readable figures, and the only issue date is the upload time, which for many files is months after the week (re-uploads). A forecast whose issue date is unknown cannot be scored fairly.
- **Re-uploads.** Grid-India sometimes uploads a day's note again under a new file name (2025-06-23 and 2025-07-18, seen 2026-12-23, same values). Rows are kept one per date, the newest file winning, so a re-upload changes only the `file` column.
- **A note that does not parse is reported, not guessed.** It is listed as UNREADABLE and the rest continue.

## Usage

```
python Scrapings/fetch_gridindia_forecast.py         # daily: this and last financial year, new notes only
python Scrapings/fetch_gridindia_forecast.py --all   # every year listed
```
