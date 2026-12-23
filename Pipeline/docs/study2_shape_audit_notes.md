# Notes: ML/Study2/shape_audit.py

**Runs:** by hand, about 2 minutes (`--checks` 90 seconds); nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv` (through `study2_io.load_study2()`), `Dataset/study1_daily.csv`
**Tests:** `tests/test_shape_audit.py` (includes a check that no input sees the future)
**Added:** 2026-12-23

---

## In plain English

India's frequency jumps on the hour (`study2_hour_boundary_notes.md`), but the violation model knew only the hour, not the minute. Telling it the usual shape of the coming slots makes it better at every warning time, most of all at naming the exact slot.

## Results (2026, retrained each quarter, PR-AUC)

| Target | Best rule | Live inputs | With shape and history | Gain over live inputs (95%) | Gain over best rule (95%) |
|---|---|---|---|---|---|
| Any of next 4 slots (live target) | 0.324 | 0.333 | **0.371** | +0.019 to +0.052 | +0.023 to +0.067 |
| Exactly 15 minutes ahead | 0.413 | 0.318 | **0.427** | +0.083 to +0.135 | -0.019 to +0.044 |
| Exactly 30 minutes ahead | 0.259 | 0.143 | **0.283** | +0.102 to +0.177 | -0.007 to +0.059 |
| Exactly 60 minutes ahead | 0.130 | 0.098 | **0.197** | +0.064 to +0.131 | +0.041 to +0.094 |
| Exactly 120 minutes ahead | **0.109** | 0.045 | 0.104 | +0.039 to +0.079 | -0.039 to +0.020 |

The best rule up to 60 minutes is the current frequency carried forward by the usual change between the two slots. At 120 minutes it is how often that slot was in violation over 28 days.

## Other limits and seeds (`--checks`; live target)

| Event | Rate | Best rule | v1 | v2 | v2 over v1 (95%) | v2 over rule (95%) |
|---|---|---|---|---|---|---|
| Outside 49.7 to 50.2 Hz (live), seeds 42, 1, 2 | 0.046 | 0.324 | 0.330, 0.333, 0.327 | **0.370, 0.368, 0.365** | all above +0.019 | all above +0.019 |
| Outside 49.8 to 50.15 Hz | 0.091 | 0.382 | 0.377 | **0.434** | +0.046 to +0.067 | +0.036 to +0.068 |
| Outside 49.90 to 50.05 Hz (the Grid Code's band) | 0.553 | 0.741 | 0.758 | **0.780** | +0.019 to +0.026 | +0.032 to +0.046 |
| Below 49.7 Hz only | 0.022 | 0.453 | 0.309 | 0.458 | +0.097 to +0.192 | -0.036 to +0.040 |
| Above 50.2 Hz only | 0.024 | 0.230 | 0.260 | **0.305** | +0.023 to +0.063 | +0.052 to +0.099 |

The gain over v1 holds in every row. For low frequency alone, the carried-forward rule is as good as the model. The Grid Code band is the one in Regulation 30(1) of the 2023 code, as quoted in a [CERC order of 2025](https://cercind.gov.in/2025/orders/2-SM-2025.pdf). This check uses the live label column where the table above rebuilds it, so v1's score for the live target differs a little (0.330 against 0.333).

Ramp-shock model against its rule (the share of the last 7 days with a ramp in the next hour), by the size that counts as a ramp:

| Ramp over | Rate | Rule | Model | Model over rule (95%) |
|---|---|---|---|---|
| 2,100 MW | 0.491 | 0.888 | 0.929 | +0.036 to +0.046 |
| 2,800 MW | 0.305 | 0.830 | 0.887 | +0.049 to +0.064 |
| 3,500 MW (live) | 0.180 | 0.780 | 0.847 | +0.055 to +0.079 |
| 4,200 MW | 0.102 | 0.711 | 0.798 | +0.069 to +0.107 |
| 4,900 MW | 0.058 | 0.674 | 0.736 | +0.036 to +0.093 |

## What it means

- **It changes an earlier conclusion.** `study2_lead_time_notes.md` found little skill at naming the exact slot past 15 minutes. Part of that was a missing input, not the grid: with the shape, 30 minutes ahead is about as good as 15 minutes was without it.
- **The simple rule is again hard to beat.** At 15 and 30 minutes, one line of arithmetic with the right shape does about as well as the model. On the live target and at 60 minutes the model is clearly ahead.
- Separate models for high and low frequency, a natural idea since they have different causes, did not help the combined score (one-off run).

## Cautions

- 2026 was used to compare the variants, so these scores lean optimistic. The live log is the real test.
- September and October 2026 hold many of the events. Without them the gain on the live target is smaller (0.278 against 0.257).
- **Live since 2026-12-24** as `risk-v2`. "Live inputs" above means `risk-v1`; the script now calls them "v1 inputs".
