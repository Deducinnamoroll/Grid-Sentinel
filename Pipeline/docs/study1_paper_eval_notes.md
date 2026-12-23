# Notes: ML/Study1/paper_eval.py

**Runs:** by hand (not in CI); about 5 minutes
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

**5. Regions and states** (fixed split, 1,063 test days from 2024 with a day-ahead weather forecast; 27 areas, so p-values are adjusted with Holm, which bounds the chance of any false claim, and with Benjamini-Hochberg, the false discovery rate):

| | Weather beats no weather (mean) | Significant after Holm (BH) | Weather significantly worse | Weather model significantly beats naive (Holm) |
|---|---|---|---|---|
| Regions | 5 of 5 | 5 (5) | 0 | 5 of 5 |
| States | 19 of 22 | 15 (18) | 0 | 15 of 22 |

Largest gains: East 3.90% to 3.11%, North 4.06% to 3.39%, West Bengal 5.72% to 4.74%, Haryana 6.55% to 5.60%. Weather is a little worse in Jharkhand, Kerala and Madhya Pradesh, none significantly. **Seven states do not clearly beat naive persistence** (repeating the made day's peak) after adjustment: Andhra Pradesh, Bihar, J&K and Ladakh, Jharkhand, Madhya Pradesh, Rajasthan and Telangana; in J&K, Jharkhand and Madhya Pradesh the model is slightly worse than naive on average. These are states whose peak is steady from day to day (naive is already 3.6% to 4.8%), or, for Telangana (10%), whose series has large jumps the model cannot foresee. A paper should report them; the States tab already shows each state's live error beside two naive baselines.

**6. Worst days** (the live model's 20 largest errors of 1,063, all 6.2% to 10.7%):

- The worst 5% of days (54) carry 32% of all squared error.
- By kind of day (mean absolute error): holiday within a day of the target 2.26% against 1.88% on other days; a made day 5% or more off its previous week (the forecast starts from an odd base) 2.22% against 1.88%; Sundays 2.41%, the worst weekday, against 1.70% on Mondays. Rainy days (the wettest 10%) are no worse (1.89%).
- The national day-ahead weather forecast is rarely the cause: it missed the national maximum temperature by 1.5 C or more on only 12 days. Averaged over 23 states, local storms and heat do not show, so some of the worst days (2026-05-30, +10.7%; 2024-04-23, +8.2%) have no visible cause in the national data.
- Some are explained: 2024-11-01, the day after Diwali, fell further than the -10% correction (+7.7%); 2025-03-17, the Monday after Holi, was forecast from a Holi weekend 7% below normal (-8.0%); 2026-03-24 from a made day 9% low (-7.0%).
- Of the 20 worst, the forecast was too high on 13.

Suggested next steps from this: regional weather (or the spread of weather across states) as national features, and the made day's own holiday status, which the correction ignores.

**Reproducibility.** Every table above comes from one command. LightGBM runs with `random_state=42`, `deterministic=True` and `force_row_wise=True`; two full runs on 2026-12-23 printed byte-identical output. Each run prints its data snapshot first, here `study1_daily.csv` to 2026-12-22 (sha256 d98a2aab7571), `weather_daily` 55978e74f7f2, `weather_forecast_d1` ce8119b67150, and Python 3.14.3, lightgbm 4.6.0, statsmodels 0.15.0, scikit-learn 1.9.0, scipy 1.18.0, pandas 3.0.2, numpy 2.4.4. The data grow daily, so a later run gives slightly different numbers; for a paper, tag the commit used and cite that snapshot.

## Data issue found along the way

2020-03-24 had a stored national peak of 0 MW (an error in NLDC's report). It broke the ARIMA's log, and it had sat in every model's training data. Fixed at the source; see `parse_psp_pdf_xls_notes.md`. All figures above are after the fix.

## Limits

- The full day-ahead weather forecast is stored only from 2024 (temperature only before), so the rolling origin starts in 2024 and the range comparison has one burn-in year.
- The ARIMA's parameters are fitted once (2019 to 2023, gap days interpolated for the fit only) and then filtered forward; refitting it would be fairer to it but slow.
- Regional and state results (part 5) use the fixed split only; no rolling origin or range study per area.
- The worst-day tags are the data's own signals (holiday list, weather, unserved energy), not a check of news reports for each day.

## Usage

```
python ML/Study1/paper_eval.py                # every part, about 5 minutes
python ML/Study1/paper_eval.py --parts 1,5,6  # some parts (4 runs 3 first; 2 and 6 run 1 first)
```

Needs `statsmodels` and `scikit-learn` on top of the usual requirements.

## Part 7 and the model change, 2026-12-23

Part 7 tested fixes suggested by part 6, against the model as it was on 2026-12-22 (1,063 test days):

| Arm | MAPE | Apr-Jun | Near festivals (75 days) | DM vs before (p) |
|---|---|---|---|---|
| Before | 1.94% | 2.02% | 2.42% | |
| + regional weather (each region's tmax, its change, rain) | 1.89% | 2.01% | 2.63% | -2.10 (0.036) |
| + festival windows (Holi, Dussehra, both Eids) | 1.92% | 2.06% | 2.35% | -1.40 (0.16) |
| Both (live from 2026-12-23) | 1.88% | 2.05% | 2.53% | -2.68 (0.0075) |
| Both + weather spread across states | 1.90% | 2.10% | 2.47% | -1.62 (0.11) |

On the rolling origin, both together went from 1.87% to 1.84%, better in 2024, 2025 and 2026 (p 0.10). Adopted for the national forecast only (`weather.MODEL_VARS`, `features.NATIONAL_WINDOWS`); regions and states are unchanged. Days near festivals got slightly worse with regional weather, which is worth watching.

The tables in parts 1 to 6 above are from before this change. After it: live 1.88% (every baseline still worse, p <= 0.001); against Grid-India 1.84% vs 2.40%, closer on 65% of days (DM p 2e-11); rolling origin 1.84% vs 1.88% fixed (p 0.24); seasonal range coverage 78.8% overall, 80% in April to June. Rerun `paper_eval.py` for the full refreshed tables.
