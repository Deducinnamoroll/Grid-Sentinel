# Notes: ML/Study1/blend_eval.py

**Runs:** by hand, about 30 seconds, or 40 with `--areas`; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`, `Dataset/weather_forecast_d1.csv`, `Dataset/gridindia_forecast_error_daily.csv`
**Tests:** `tests/test_shape_audit.py`
**Added:** 2026-12-23

---

## In plain English

The weekday bias and a fix for it were published before us (Clements, Hurn and Li 2016): give recent demand a separate effect for each weekday, in a linear model. Put on our data, that fix does about as well as our own model. Averaging the two is clearly better than either.

## Results (1,061 test days, 2024-01-20 to 2026-12-21, 2 days ahead)

| | MAPE | Weekday spread | Against `national-v1` (Diebold-Mariano) |
|---|---|---|---|
| Blend + our correction | **1.69%** | 0.26 | p < 0.0001 |
| Blend, no correction | 1.71% | 0.48 | p < 0.0001 |
| Ridge with weekday lags + correction | 1.73% | 0.20 | p 0.05 |
| Ridge with weekday lags | 1.78% | 0.35 | p 0.40 |
| LightGBM + correction (`national-v1`) | 1.82% | 0.42 | |
| LightGBM | 1.89% | 0.79 | worse |

- The blend is better in 2024, 2025 and 2026 (1.72, 1.56, 1.79 against 1.84, 1.74, 1.87).
- **Walk-forward** (retrained every 28 days, one-off script): 1.69% against 1.81%, p < 0.0001. A first version was better in all four seasons and cut under-forecasts of more than 3% from 10.1% to 8.4% of days.
- **Against Grid-India** on the same 719 days: 1.64% against 2.40%, closer on 69% of days (`national-v1` 1.78%, 64%).
- **It does not hinge on the settings.** Walk-forward with penalties of 1, 10 and 100, and with missing training inputs set to zero or their rows dropped, all six versions scored 1.69% to 1.74%.
- Starting from the average weekday step or from last week's same weekday, or using larger trees, was worse. The last-week arm is given no input for the change since then; with one, in a one-off run, it reached 2.40%, still well behind.

The `national-v1` row is 1.82% here and 1.80% in `paper_eval.py`. The recipe is the same; this script drops the few training days with no usable target, which changes when training stops.

## Regions and states (`--areas`)

None of these 38 series had a part in choosing the blend, which makes this the stronger test. Same split; p-values are Holm-adjusted over all 38.

| | Areas | Median MAPE, before to after | Better | Significantly better | Significantly worse |
|---|---|---|---|---|---|
| Regions | 5 | 3.20% to 2.95% | 5 | 5 | 0 |
| States with weather | 22 | 4.22% to 3.93% | 22 | 20 | 0 |
| States and UTs without weather | 11 | 6.17% to 5.55% | 11 | 9 | 0 |

It significantly beats repeating the latest day in all 5 regions, all 22 states with weather and 10 of the 11 without (not Tripura). The areas share weather and holidays, so 38 wins are not 38 independent tests.

## What it means

- Ours is not a better fix than the published one. The gain comes from two different kinds of model making partly different errors (correlation 0.8).
- The bias in LightGBM is not only heavy regularisation: larger trees keep most of it (0.69 against 0.79).
- Averaging forecasts is a standard idea. The paper should present the blend as the best model, not as a new method.

## Cautions

- Several arms were compared on the same test days. The blend uses equal weights set without tuning, and its p-value is far below what that could explain, but the live log is the real test.
- **Live since 2026-12-24** as `national-v2`, `regional-v2` and `states-v2`. As live, a day missing any input the ridge needs keeps the LightGBM's forecast. `--areas --write` refreshes `ML/Study1/area_results.json`, which the dashboard shows.

## Ranges with the averaged forecast (`--rolling`, under 1 minute)

Both models retrained every 28 days on everything known, 1,063 forecasts from 2024: 1.81% for the LightGBM, 1.69% for the average (DM -5.52, p 4e-08). The 80% ranges below are built on each forecast's own past errors and scored on 716 days from 2025, as in `paper_eval.py` part 4.

| Method, on the averaged forecast | Coverage | Apr-Jun | Jul-Sep | Oct-Nov | Dec-Mar | Width | Interval score | p against rolling |
|---|---|---|---|---|---|---|---|---|
| Fixed (LightGBM's 2023 errors) | 81.0% | 76% | 79% | 80% | 87% | 5.60% | 7.75% | 0.36 |
| Rolling, last 180 | 79.3% | 73% | 80% | 81% | 83% | 5.30% | 7.80% | |
| **Seasonal (live)** | **79.6%** | **82%** | 77% | 79% | 81% | 5.40% | 7.74% | 0.42 |
| Adaptive conformal (gamma 0.01) | 80.0% | 78% | 82% | 81% | 80% | 5.45% | 7.81% | 0.95 |
| Seasonal and adaptive | 80.2% | 83% | 77% | 80% | 81% | 5.45% | 7.80% | 0.96 |

The live method still covers close to 80%, now with a narrower range (5.40% against 5.70% with the LightGBM alone) and a better interval score (7.74% against 8.31%). Rolling still covers too few April to June days. No method has a significantly better score than rolling, and adaptive conformal ranges are not better than ours. Nothing changed live.

Until the averaged model has about a year of its own logged errors, the live range also draws on errors from the older model, which are a little larger, so it may be slightly too wide.
