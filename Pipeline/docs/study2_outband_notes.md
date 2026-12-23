# Notes: ML/Study2/outband_backtest.py

**Runs:** by hand; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`, `Dataset/weather_forecast_d1.csv` (if present)
**Added:** 2026-12-23

---

## In plain English

The live frequency model asks a narrow question: will grid frequency leave 49.7 to 50.2 Hz in the next hour? That happens in about 3 to 5% of 15-minute slots, and the model's PR-AUC is about 0.15 to 0.17, a modest lift over chance. This work tried three ways to do better, and none did. The results are kept so nobody has to repeat them.

## Test 1: a daily target instead of a 15-minute one

Target: the share of the day after tomorrow that frequency spends outside the normal band of 49.9 to 50.05 Hz (100 minus `freq_pct_499_5005`). That is the "time out of band" figure the dashboard reports; it averaged 24% of the day over 2024 to 2026 and has been rising (31% in September 2026, 30.5% so far in December).

Split as in Study 1: train 2019 to 2022, validation 2023, test 2024 on (1,082 test days), forecast made on day D for day D+2.

| Forecast | MAE (points of the day) | R² |
|---|---|---|
| Last 30 days' average | 4.43 | 0.12 |
| LightGBM: lags, rolling means, generation mix, demand, calendar | 4.40 to 4.55 | 0.11 |
| The same plus target-day weather (observed, so an upper bound) | 4.55 | 0.11 |

Day-to-day persistence is real but weak (autocorrelation 0.57 at one day, 0.46 at two), and nothing in the daily data adds to a 30-day average. Ridge regression and smaller trees gave the same answer (best 4.40, a 0.7% gain, within noise).

## Test 2: weather in the 15-minute classifier

The live classifier's features plus the day's national weather (temperature, humidity, rain, solar radiation, degree days), on the split in `03_violation_baseline.ipynb` (train November 2024 to June 2025, validation second half of 2025, test 2026). Observed weather was used, so this is the most weather could help:

| Model | PR-AUC (test 2026, base rate 4.6%) |
|---|---|
| Live features | 0.173 |
| + weather | 0.113 |

Worse, not better. Daily weather is one value for all 96 slots of a day, so with only about 240 training days it mostly lets the trees memorise which days were bad. This test was a one-off script and is not in the repository; the numbers above are its output.

## Test 3: CEA forced outages in the daily model

CEA's all-India forced outage of coal, lignite and nuclear capacity (`Dataset/cea_outages_daily.csv`, major plus minor) and planned outage, each as the day's level and its change from the past week's mean, added to Test 1's model. MAE 4.405 against 4.41 without them, and the outage change correlates 0.03 with the part of out-of-band time the 30-day average misses. No help: the capacity on outage moves slowly, while frequency excursions happen within minutes.

## What this means

Frequency excursions on India's grid are driven by things this data does not see at the right speed: individual unit trips as they happen, schedule changes at the hour boundaries, and inter-regional flow swings. Daily aggregates, of weather or of outages, cannot anticipate them. More 15-minute SCADA history as it accumulates is the most likely help. The live classifier is unchanged.

A later audit, `study2_violation_audit_notes.md` (2026-12-23), found the gains that daily data could not give in the 15-minute data itself: the distance from 50 Hz and to the band edge, the same slot on earlier days, and steadier training settings raise the classifier's PR-AUC from 0.252 to 0.335.

## Usage

```
python ML/Study2/outband_backtest.py
```
