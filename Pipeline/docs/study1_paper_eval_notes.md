# Notes: ML/Study1/paper_eval.py

**Runs:** by hand (not in CI); about 5 minutes
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`, `Dataset/weather_forecast_d1.csv`, `Dataset/gridindia_forecast_error_daily.csv`
**Writes:** nothing; prints its results
**Added:** 2026-12-23

---

## In plain English

The evaluation a research paper on the national demand forecast would need: is the model better than standard alternatives, does every part of it help, is the win over Grid-India's own forecast more than luck, does it hold when the model is retrained as it goes, and which way of setting the 80% range works best. Every forecast uses only what a live run would have had on the day it was made: the day-ahead weather forecast, never the weather that happened.

## Results (run 2026-12-23, live model with regional weather, festival windows and the weekday correction)

**1. Baselines and ablation** (train 2019 to 2022, validation 2023; 1,061 test days, 2024-01-20 to 2026-12-21; Diebold-Mariano test of each arm against the live model on absolute percentage error, Harvey-Leybourne-Newbold corrected; positive statistic means the arm is worse). "Live" includes the weekday correction (part 8) since 2026-12-23; every part below that uses the live forecast uses it with the correction.

| Arm | MAPE | Apr to Jun | RMSE (MW) | DM vs live (p) |
|---|---|---|---|---|
| Naive (made day's peak) | 3.13% | 3.14% | 9,176 | +15.9 (<0.0001) |
| Seasonal naive (a week before) | 3.86% | 4.69% | 11,466 | +13.1 (<0.0001) |
| Seasonal ARIMA(1,1,1)(1,0,1)7 + holiday | 2.14% | 2.65% | 6,361 | +6.0 (<0.0001) |
| Ridge, weather + holiday | 2.32% | 2.46% | 6,565 | +10.0 (<0.0001) |
| LightGBM, base | 2.53% | 2.67% | 7,579 | +9.3 (<0.0001) |
| LightGBM + holiday | 2.35% | 2.80% | 6,850 | +9.4 (<0.0001) |
| LightGBM + weather | 2.09% | 1.92% | 6,444 | +4.4 (<0.0001) |
| LightGBM + weather + holiday | 1.88% | 2.05% | 5,410 | +5.4 (<0.0001) |
| **+ weekday correction (live)** | **1.80%** | **2.01%** | **5,209** | |

Every arm is worse than the live model, and each of its three additions (weather, holiday correction, weekday correction) helps on its own. The seasonal ARIMA is the strongest baseline. The holiday correction slightly worsens April to June (no big festivals then; the small corrections on minor holidays add noise) but wins overall.

**2. Against Grid-India** (719 days, 2024-01-20 to 2026-01-13): ours 1.77%, NLDC 2.40%, ours closer on 66% of days. DM -7.87 (p < 0.0001); with 7 lags for autocorrelation, -7.69. By year: 2024 1.81% against 2.53%; 2025 1.75% against 2.30%. Caveats as in `fetch_gridindia_forecast_notes.md`: NLDC's figure is self-reported and its forecast is made a day later.

**3. Rolling origin** (retrained every 28 days on everything known, from 2024; 1,063 forecasts, each with the weekday correction from its own past errors): 1.81% against 1.80% for the model frozen at 2022 (DM +0.16, p 0.87). Before the weekday correction it was 1.84% against 1.88% (p 0.24). By year 1.86%, 1.68%, 1.88%. Retraining does not help once the weekday bias is taken out: much of what retraining gained was the model tracking that bias. The live forecast retrains daily anyway; it costs nothing.

**4. Ranges** (80%, on the rolling-origin forecasts with the weekday correction; 2024 is a burn-in year, scored on 716 days from 2025):

| Method | Coverage | Apr-Jun | Jul-Sep | Oct-Nov | Dec-Mar | Monthly SD | Width | Interval score | DM vs rolling (p) |
|---|---|---|---|---|---|---|---|---|---|
| Fixed (2023 validation) | 77.0% | 73% | 70% | 79% | 85% | 10.4 pt | 5.63% | 8.37% | -0.91 (0.37) |
| Rolling, last 180 | 78.8% | 72% | 77% | 83% | 83% | 10.1 pt | 5.73% | 8.42% | |
| Seasonal (±45 days of the year, live) | 78.4% | 81% | 76% | 78% | 79% | 9.3 pt | 5.70% | 8.31% | -1.28 (0.20) |
| ACI (gamma 0.01) | 79.9% | 75% | 82% | 83% | 81% | 10.1 pt | 5.78% | 8.45% | +0.78 (0.43) |
| Seasonal + ACI | 79.6% | 82% | 77% | 81% | 79% | 9.1 pt | 5.93% | 8.35% | -0.67 (0.50) |

No method has a significantly better interval score than rolling. Rolling under-covers April to June (72% for an 80% range), the season when the grid is most stressed; the seasonal method brings that to 81% at a slightly narrower width, with the lowest interval score. That is a real but modest finding, not a new method that wins. The national live range switched to the seasonal method on 2026-12-23 (see `study1_predict_notes.md`).

**5. Regions and states** (fixed split, 1,063 test days from 2024 with a day-ahead weather forecast; 27 areas, so p-values are adjusted with Holm, which bounds the chance of any false claim, and with Benjamini-Hochberg, the false discovery rate):

| | Weather beats no weather (mean) | Significant after Holm (BH) | Weather significantly worse | Weather model significantly beats naive (Holm) |
|---|---|---|---|---|
| Regions | 5 of 5 | 5 (5) | 0 | 5 of 5 |
| States | 19 of 22 | 15 (18) | 0 | 15 of 22 |

Largest gains: East 3.90% to 3.11%, North 4.06% to 3.39%, West Bengal 5.72% to 4.74%, Haryana 6.55% to 5.60%. Weather is a little worse in Jharkhand, Kerala and Madhya Pradesh, none significantly. **Seven states do not clearly beat naive persistence** (repeating the made day's peak) after adjustment: Andhra Pradesh, Bihar, J&K and Ladakh, Jharkhand, Madhya Pradesh, Rajasthan and Telangana; in J&K, Jharkhand and Madhya Pradesh the model is slightly worse than naive on average. These are states whose peak is steady from day to day (naive is already 3.6% to 4.8%), or, for Telangana (10%), whose series has large jumps the model cannot foresee. A paper should report them; the States tab already shows each state's live error beside two naive baselines.

**6. Worst days** (the live model's 20 largest errors of 1,063, all 6.0% to 11.0%):

- The worst 5% of days (54) carry 33% of all squared error.
- By kind of day (mean absolute error): holiday within a day of the target 2.26% against 1.72% on other days; a made day 5% or more off its previous week (the forecast starts from an odd base) 2.06% against 1.75%; Sundays 2.19%, still the worst weekday, against 1.66% on Mondays (5 of the worst 20 are Sundays; 7 before the weekday correction). Rainy days (the wettest 10%) are no worse (1.87%).
- The national day-ahead weather forecast is rarely the cause: it missed the national maximum temperature by 1.5 C or more on only 12 days (2.45% on those). Averaged over 23 states, local storms and heat do not show, so some of the worst days (2026-05-30, +11.0%; 2024-04-23, +8.4%; 2026-08-28, +8.1%) have no visible cause in the national data.
- Some are explained: 2024-11-01, the day after Diwali, fell further than the -10% correction (+7.9%). Before the festival windows, 2025-03-17 (the Monday after Holi) and 2026-03-24 were also among the worst 20; with them, neither is.
- Of the 20 worst, the forecast was too high on 16.

These led to parts 7 and 8 (which were tested on the forecast before the weekday correction; part 8 is what added it). What is left: days with no visible cause in national or regional data.

**5b. Festival windows and a naive blend, by area** (same days as part 5; added 2026-12-23). Two ideas for the areas: the national festival windows, and a weighted average of the weather model and holiday-corrected persistence, its weight on the model chosen on 2023 from 0, 0.1, ..., 1.

- Festival windows: better in 2 of 5 regions and 9 of 22 states, medians unchanged (regions 3.37% to 3.36%, states 4.30% to 4.32%). Significantly better (unadjusted p < 0.05) in Tamil Nadu and Uttarakhand, significantly worse in Maharashtra, West Bengal, Andhra Pradesh and Karnataka. Not adopted: what helps nationally (Holi, Dussehra and Eid move national demand) is noise at state level, where each festival matters in some states only.
- Blend: 2023 picked a weight of 1 (the model alone) for every region and 19 of 22 states, so on test days nothing changes. Of the others, Jharkhand (weight 0.9) improved from 4.77% to 4.72% (DM p < 0.001) but still does not beat naive; Maharashtra (0.9) did not move; Chhattisgarh (0) got worse, 3.51% to 3.84%. No state moves from "does not beat naive" to "beats it". Not adopted. Persistence is already the model's starting point (it predicts the change from the made day), so averaging with it adds little.

So the seven flagged states stay flagged.

**5c. The weekday correction by area** (added 2026-12-23; same days, the weather model with the national rule: half the mean signed error of the last 26 same-weekday forecasts). Better in all 5 regions (median 3.37% to 3.17%; significant after Holm in 4, the East's 3.11% to 3.08% is not) and in 18 of 22 states (median 4.30% to 4.22%; 12 significant after Holm). Significantly worse in 2 states: Telangana (9.60% to 10.57%, the series with large unexplained jumps, where a recent bias is a poor guide) and J&K and Ladakh (3.78% to 3.85%); Himachal Pradesh and Odisha are slightly worse, not significantly. Live for all regions and for the 20 tested states except those two (`predict_regional.py`, `predict_states.py`, `WEEKDAY_SKIP`). The two were left out on what the test years showed, so the state gain is slightly optimistic; states without weather (not in this test) are not corrected. What would help them is not a different blend but a reason their peak moves: Telangana's series has large jumps the data does not explain, and the others are steady enough that persistence is hard to beat.

**8. Weekday bias** (added 2026-12-23). The live model over-forecasts Sundays (+1.5% on average, in every year: +1.6%, +1.3%, +1.5%) and under-forecasts Tuesdays (-1.4%). A Sunday forecast starts from a Friday's peak and a Tuesday one from a Sunday's; the model learns the average weekday step but leaves a bias. Each forecast is divided by 1 + the mean signed error of the last K forecasts for the same target weekday whose actual was known on the made day (at least 4), in full or half:

| Forecasts | Variant | MAPE | Sunday | Tuesday | DM vs none (p) |
|---|---|---|---|---|---|
| Fixed split | none | 1.88% | 2.46% | 2.15% | |
| Fixed split | K=8 | 1.85% | 2.22% | 1.92% | -0.76 (0.45) |
| Fixed split | K=8, half | 1.79% | 2.20% | 1.93% | -4.58 (<0.0001) |
| Fixed split | K=26 | 1.81% | 2.13% | 1.88% | -2.58 (0.01) |
| Fixed split | **K=26, half (live)** | **1.80%** | 2.19% | 1.95% | -5.37 (<0.0001) |
| Rolling origin | none | 1.84% | 2.26% | 1.95% | |
| Rolling origin | K=8 | 1.89% | 2.27% | 1.96% | +1.36 (0.17) |
| Rolling origin | K=8, half | 1.80% | 2.18% | 1.87% | -2.04 (0.04) |
| Rolling origin | K=26 | 1.84% | 2.19% | 1.86% | -0.10 (0.92) |
| Rolling origin | **K=26, half (live)** | **1.81%** | 2.18% | 1.86% | -2.74 (0.006) |

The full correction overshoots (recent bias is a noisy estimate of next week's), so half is consistently better, on both sets of forecasts. K=26 (half a year) is the most stable of the half corrections across both and is what went live; K=8 and K=13 are within noise of it. Regional and state forecasts are not corrected (not tested). The live log has a new column, `model_mw`, the forecast before this correction, so the bias is always measured on the model's own errors and corrections do not stack.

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
python ML/Study1/paper_eval.py --parts 1,5,6  # some parts (4 runs 3 first; 2, 6 and 8 run 1 first)
python ML/Study1/paper_eval.py --parts 5 --write  # also rewrite ML/Study1/area_results.json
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

Parts 1 to 6 above are from after this change. Part 5 (regions and states) does not depend on it.
