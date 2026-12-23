# Notes: ML/Study1/blend_eval.py

**Runs:** by hand, about 30 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`, `Dataset/weather_forecast_d1.csv`, `Dataset/gridindia_forecast_error_daily.csv`
**Tests:** `tests/test_shape_audit.py`
**Added:** 2026-12-23

---

## In plain English

The weekday bias and a fix for it were published before us (Clements, Hurn and Li 2016): give recent demand a separate effect for each weekday, in a linear model. Put on our data, that fix does about as well as our own model. Averaging the two is clearly better than either.

## Results (1,061 test days, 2024-01-20 to 2026-12-21, 2 days ahead)

| | MAPE | Weekday spread | Against live (Diebold-Mariano) |
|---|---|---|---|
| Blend + our correction | **1.70%** | 0.23 | p < 0.0001 |
| Blend, no correction | 1.71% | 0.42 | p < 0.0001 |
| Ridge with weekday lags + correction | 1.74% | 0.22 | p 0.06 |
| Ridge with weekday lags | 1.79% | 0.41 | p 0.58 |
| LightGBM + correction (live) | 1.82% | 0.42 | |
| LightGBM | 1.89% | 0.79 | worse |

- The blend is better in 2024, 2025 and 2026 (1.74, 1.58, 1.78 against 1.84, 1.74, 1.87).
- **Walk-forward** (retrained every 28 days, one-off script): 1.70% against 1.81%, p < 0.0001, better in all four seasons. Under-forecasts of more than 3% fall from 10.1% to 8.4% of days.
- **Against Grid-India** on the same 719 days: 1.65% against 2.40%, closer on 70% of days (live model 1.78%, 64%).
- Starting from the average weekday step or from last week's same weekday, or using larger trees, was worse. The last-week arm is given no input for the change since then; with one, in a one-off run, it reached 2.40%, still well behind.

The live row here is 1.82% and in `paper_eval.py` 1.80%. The recipe is the same; this script drops the few training days with no usable target, which changes when training stops.

## What it means

- Ours is not a better fix than the published one. The gain comes from two different kinds of model making partly different errors (correlation 0.8).
- The bias in LightGBM is not only heavy regularisation: larger trees keep most of it (0.69 against 0.79).
- Averaging forecasts is a standard idea. The paper should present the blend as the best model, not as a new method.

## Cautions

- Several arms were compared on the same test days. The blend uses equal weights set without tuning, and its p-value is far below what that could explain, but the live log is the real test.
- Not tried on regions and states.
- **Live since 2026-12-24** as `national-v2`. "Live" in the table above means `national-v1`.
