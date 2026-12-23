# Notes: ML/Study1/paper_eval.py

**Runs:** by hand (not in CI); about 3 minutes
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`, `Dataset/weather_forecast_d1.csv`, `Dataset/gridindia_forecast_error_daily.csv`
**Writes:** nothing; prints its results
**Added:** 2026-12-23

---

## In plain English

The evaluation a research paper on the national demand forecast would need: is the model better than standard alternatives, does every part of it help, is the win over Grid-India's own forecast more than luck, does it hold when the model is retrained as it goes, and which way of setting the 80% range works best. Every forecast uses only what a live run would have had on the day it was made: the day-ahead weather forecast, never the weather that happened.

## Results (run 2026-12-23)

**1. Baselines and ablation** (train 2019 to 2022, validation 2023; 1,061 test days, 2024-01-20 to 2026-12-21; Diebold-Mariano test of each arm against the live model on absolute percentage error, Harvey-Leybourne-Newbold corrected; positive statistic means the arm is worse):

| Arm | MAPE | Apr to Jun | RMSE (MW) | DM vs live (p) |
|---|---|---|---|---|
| Naive (made day's peak) | 3.13% | 3.14% | 9,176 | +14.2 (<0.0001) |
| Seasonal naive (a week before) | 3.86% | 4.69% | 11,466 | +12.1 (<0.0001) |
| Seasonal ARIMA(1,1,1)(1,0,1)7 + holiday | 2.16% | 2.61% | 6,390 | +3.5 (0.0005) |
| Ridge, weather + holiday | 2.34% | 2.43% | 6,604 | +8.2 (<0.0001) |
| LightGBM, base | 2.53% | 2.67% | 7,579 | +7.4 (<0.0001) |
| LightGBM + holiday | 2.35% | 2.76% | 6,878 | +6.8 (<0.0001) |
| LightGBM + weather | 2.14% | 1.97% | 6,463 | +3.4 (0.0006) |
| **LightGBM + weather + holiday (live)** | **1.94%** | **2.02%** | **5,528** | |

Every arm is worse than the live model, and each of its two additions (weather, holiday correction) helps on its own. The seasonal ARIMA is the strongest baseline. The holiday correction slightly worsens April to June (no big festivals then; the small corrections on minor holidays add noise) but wins overall.

**2. Against Grid-India** (719 days, 2024-01-20 to 2026-01-13): ours 1.90%, NLDC 2.40%, ours closer on 63% of days. DM -5.98 (p < 0.0001); with 7 lags for autocorrelation, -6.24. By year: 2024 1.90% against 2.53%; 2025 1.90% against 2.30%. Caveats as in `fetch_gridindia_forecast_notes.md`: NLDC's figure is self-reported and its forecast is made a day later.

**3. Rolling origin** (retrained every 28 days on everything known, from 2024; 1,063 forecasts): 1.87% against 1.94% for the model frozen at 2022 (DM -2.08, p 0.04). By year 1.93%, 1.78%, 1.91%. The live forecast retrains daily, so its accuracy should be at least this.

**4. Ranges** (80%, on the rolling-origin forecasts; 2024 is a burn-in year, scored on 716 days from 2025):

| Method | Coverage | Apr-Jun | Jul-Sep | Oct-Nov | Dec-Mar | Monthly SD | Width | Interval score | DM vs rolling (p) |
|---|---|---|---|---|---|---|---|---|---|
| Fixed (2023 validation) | 79.9% | 80% | 73% | 77% | 86% | 9.9 pt | 5.86% | 8.46% | -1.27 (0.20) |
| Rolling, last 180 (live) | 78.4% | 72% | 73% | 82% | 85% | 11.2 pt | 5.77% | 8.52% | |
| Seasonal (±45 days of the year) | 80.0% | 84% | 77% | 80% | 80% | 9.9 pt | 5.88% | 8.48% | -0.56 (0.58) |
| ACI (gamma 0.01) | 80.0% | 75% | 79% | 84% | 83% | 9.1 pt | 6.05% | 8.55% | +0.64 (0.52) |
| Seasonal + ACI | 80.3% | 83% | 77% | 82% | 80% | 9.7 pt | 5.97% | 8.54% | +0.30 (0.76) |

No method has a significantly better interval score than the live one. The live (rolling) range under-covers April to June (72% for an 80% range), the season when the grid is most stressed; the seasonal method brings that to 84% at almost the same width. That is a real but modest finding, not a new method that wins. The national live range switched to the seasonal method on 2026-12-23 (see `study1_predict_notes.md`).

## Data issue found along the way

2020-03-24 had a stored national peak of 0 MW (an error in NLDC's report). It broke the ARIMA's log, and it had sat in every model's training data. Fixed at the source; see `parse_psp_pdf_xls_notes.md`. All figures above are after the fix.

## Limits

- The full day-ahead weather forecast is stored only from 2024 (temperature only before), so the rolling origin starts in 2024 and the range comparison has one burn-in year.
- The ARIMA's parameters are fitted once (2019 to 2023, gap days interpolated for the fit only) and then filtered forward; refitting it would be fairer to it but slow.
- One target (national peak, two days ahead). The regional and state versions are in `backtest.py --areas`.

## Usage

```
python ML/Study1/paper_eval.py
```

Needs `statsmodels` and `scikit-learn` on top of the usual requirements.
