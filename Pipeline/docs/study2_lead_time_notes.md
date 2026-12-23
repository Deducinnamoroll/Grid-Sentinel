# Notes: ML/Study2/lead_time_audit.py

**Runs:** by hand; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv` (through `study2_io.load_study2()`), `Dataset/study1_daily.csv`, `Dataset/predictions/study2_risk.csv`
**Added:** 2026-12-23

---

## In plain English

Both original risk models lost to a one-line rule, and both were rebuilt with that rule's information inside (`study2_violation_audit_notes.md`). This test asks whether the new models really beat the rules, how far ahead, and in every season.

They do on the question they are asked live ("will it happen in the next hour?"), also when nothing is wrong yet. Ramps can be ranked almost as well two hours ahead as 15 minutes ahead, because they follow the clock. Frequency excursions cannot: skill falls by more than half between 15 and 30 minutes, and up to 45 minutes the model is not clearly better than the rule at naming the exact slot.

**Update, same day:** the inputs used here (`risk-v1`) leave out the shape of the hour. With it, naming the exact slot 30 minutes ahead scores 0.283 instead of 0.143 (`study2_shape_audit_notes.md`), so the fall described here is partly a missing input.

The rules: for violations, distance of frequency from 50 Hz now; for ramps, how often the same clock slot had a ramp on the previous 7 days. All intervals are 95% day-block bootstrap intervals for model minus rule, in PR-AUC.

## Live target: any event in the next hour

Logged live-path probabilities, 2026-07-09 to 2026-12-22. "Calm" slots are those where the event is not already happening, so a hit is a warning and not persistence.

| | Slots | Rate | Model | Rule | Model minus rule |
|---|---|---|---|---|---|
| Violation, all | 15,932 | 6.4% | 0.368 | 0.302 | +0.066 (0.042 to 0.092) |
| Violation, calm only | 15,559 | 5.4% | 0.250 | 0.170 | +0.080 (0.056 to 0.110) |
| Ramp, all | 15,932 | 18.0% | 0.870 | 0.803 | +0.067 (0.052 to 0.081) |
| Ramp, calm only | 14,870 | 15.1% | 0.830 | 0.757 | +0.073 (0.056 to 0.089) |

The violation figure to quote for early warning is 0.250, not 0.368.

## By warning time: the event in one exact slot

2026, retrained each quarter. This target is harder and rarer than the live one (one slot, not any of four), so its scores are not comparable with the table above.

| Ahead | Violation model | Rule | Model minus rule | Ramp model | Ramp model + slot | Rule | (+ slot) minus rule |
|---|---|---|---|---|---|---|---|
| 15 min | 0.318 | 0.288 | +0.029 (-0.005 to 0.058) | 0.804 | 0.812 | 0.730 | +0.082 (0.072 to 0.091) |
| 30 min | 0.143 | 0.161 | -0.018 (-0.046 to 0.009) | 0.804 | 0.812 | 0.730 | +0.082 (0.070 to 0.093) |
| 45 min | 0.114 | 0.100 | +0.014 (-0.010 to 0.035) | 0.800 | 0.807 | 0.730 | +0.077 (0.066 to 0.087) |
| 60 min | 0.098 | 0.073 | +0.025 (0.007 to 0.046) | 0.794 | 0.803 | 0.730 | +0.073 (0.063 to 0.083) |
| 75 min | 0.059 | 0.043 | +0.016 (0.005 to 0.025) | 0.714 | 0.792 | 0.730 | +0.062 (0.051 to 0.072) |
| 90 min | 0.056 | 0.034 | +0.022 (0.011 to 0.032) | 0.680 | 0.788 | 0.730 | +0.058 (0.049 to 0.068) |
| 105 min | 0.052 | 0.030 | +0.022 (0.011 to 0.031) | 0.679 | 0.782 | 0.730 | +0.052 (0.042 to 0.061) |
| 120 min | 0.045 | 0.026 | +0.019 (0.010 to 0.029) | 0.690 | 0.784 | 0.730 | +0.054 (0.044 to 0.063) |

The live ramp model falls below the rule after 60 minutes only because its history inputs cover the next hour and the rule looks at the target slot. Given the rule's number for the target slot ("+ slot"), it stays ahead at every lead. The live model predicts within the hour, so it needs no change.

## By season

PR-AUC, model / rule:

| Quarter | Violation, 15 min | Violation, 30 min | Ramp + slot, 15 min | Ramp + slot, 120 min |
|---|---|---|---|---|
| 2026 Q1 | 0.238 / 0.142 | 0.139 / 0.071 | 0.866 / 0.796 | 0.851 / 0.796 |
| 2026 Q2 | 0.357 / 0.235 | 0.179 / 0.112 | 0.502 / 0.424 | 0.503 / 0.424 |
| 2026 Q3 | 0.254 / 0.269 | 0.124 / 0.144 | 0.602 / 0.482 | 0.531 / 0.482 |
| 2026 Q4 | 0.419 / 0.376 | 0.149 / 0.237 | 0.878 / 0.809 | 0.846 / 0.809 |

Ramp + slot leads in all 32 quarter-and-lead cells. The violation model leads in 28 of 32; its short-lead losses are in the second half of the year, when violations were most frequent.

## Limits

- One year. The models' inputs were chosen on the same 2026 data (`study2_violation_audit_notes.md`), so model-minus-rule is somewhat optimistic until later live data confirm it.
- The logged probabilities before 2026-12-23 were rebuilt with the new model. Each day used only data available then, but the model design was not chosen then.
- The intervals resample days; they do not cover differences between years.

## Usage

```
python ML/Study2/lead_time_audit.py          # everything, under 10 minutes
python ML/Study2/lead_time_audit.py --live   # the live-target table only
```
