# Notes: ML/Study1/horizon_bias.py

**Runs:** by hand; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`
**Added:** 2026-12-23

---

## In plain English

The live forecast predicts two days ahead, starting from the latest day it knows. A Sunday forecast starts from a Friday, a Tuesday forecast from a Sunday. It ran about 1.5% high on Sundays and 1.4% low on Tuesdays, and a weekday correction took part of that out (`study1_paper_eval_notes.md`, part 8). This test asks where the bias comes from: the weekday being predicted, or the weekday the forecast starts from?

It comes from the two being different weekdays. The bias changes pattern with every forecast distance, and at seven days ahead, where each forecast starts from the same weekday it predicts, the differences between weekdays disappear.

## Method

The live model's recipe at horizons of 1 to 7 days (LightGBM on the change from the start day, lags, calendar and weather, the holiday correction with festival windows), trained on 2019 to 2022, validated on 2023, scored on the same 1,059 target days from 2024-01-20 at every horizon. Observed target-day weather is used throughout, so falling weather-forecast skill does not mix into the comparison (errors are therefore a little lower than the live 1.80%). The correction is the live one: half the mean signed error of the last 26 forecasts for the same target weekday.

## Results

Mean signed error, (forecast - actual) / actual, by target weekday:

| Horizon | MAPE | Mon | Tue | Wed | Thu | Fri | Sat | Sun | Spread | With correction | DM (p) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 day | 1.40% | -0.79% | -0.03% | +0.21% | +0.37% | -0.24% | +0.63% | +0.46% | 0.49 | 1.37% | -3.58 (0.0004) |
| 2 days (live) | 1.82% | -0.55% | -1.30% | -0.28% | +0.11% | -0.15% | -0.18% | +1.44% | 0.83 | 1.76% | -4.85 (<0.0001) |
| 3 days | 2.13% | -0.35% | -0.28% | -1.19% | -0.15% | -0.11% | +0.52% | +1.18% | 0.74 | 2.09% | -3.55 (0.0004) |
| 4 days | 2.50% | -0.94% | -0.49% | -0.67% | -1.41% | -1.23% | -0.19% | +1.29% | 0.90 | 2.42% | -4.65 (<0.0001) |
| 5 days | 2.55% | -0.94% | -1.06% | -0.55% | -0.70% | -1.70% | -0.98% | +0.75% | 0.75 | 2.47% | -4.40 (<0.0001) |
| 6 days | 2.58% | -0.36% | -0.57% | -0.85% | +0.01% | -1.08% | -1.57% | +0.74% | 0.75 | 2.51% | -4.27 (<0.0001) |
| 7 days | 2.68% | -0.68% | -0.60% | -0.61% | -0.66% | -0.68% | -0.62% | -0.59% | **0.04** | 2.65% | -1.33 (0.18) |

"Spread" is the standard deviation of the seven weekday means, in percentage points; "DM" tests the corrected forecasts against the uncorrected ones.

By the weekday the forecast starts from, forecasts that start from a Sunday run low at every horizon from 1 to 6 days (-0.79%, -1.30%, -1.19%, -1.41%, -1.70%, -1.57%): Sunday's peak is lower than its neighbours', and the model does not fully learn how much to add back. Forecasts that land on a Sunday run high at every horizon from 1 to 6 (+0.46% to +1.44%): it does not take enough off either.

## What it means

- **The bias comes from anchoring on the last known day.** The model under-learns the step between two different weekdays, mostly into and out of Sunday. Any forecast that predicts a change from the last known day, at a horizon that is not a multiple of a week, could have it. It would be missed by a test at 7 days ahead, or by looking at average errors only.
- **It is worth correcting at every horizon but seven days.** The correction gains 0.03 to 0.08 points at 1 to 6 days, all significant, and nothing significant at 7.
- **The -0.6% at every weekday at 7 days** is a separate, uniform bias. A likely cause is demand growth that a model trained to 2022 has not seen; this was not tested.

## Limits

- One country, one model family. Whether other systems show it is untested.
- The live correction's settings were chosen on these same test years, so its gains here are slightly optimistic. The bias pattern itself does not depend on them.
- Weekday means are over about 150 days each; a difference of 0.2 points between two weekdays is within noise. The pattern across horizons, and its disappearance at 7 days, is the evidence, not any single cell.

## Usage

```
python ML/Study1/horizon_bias.py    # about 2 minutes
```
