# Notes: ML/Study2/violation_audit.py

**Runs:** by hand; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv` (through `Pipeline/study2_io.load_study2()`), `Dataset/study1_daily.csv`
**Added:** 2026-12-23

---

## In plain English

The frequency-violation model is the weakest model in the app. Each 15-minute slot, it asks: "will grid frequency leave 49.7 to 50.2 Hz in the next hour?" That happens in about 5% of slots. This audit asked what would make it better, and tested each idea on 2026 data the model had not seen.

The main finding is awkward for the live model. **A one-line rule, "how far is frequency from 50 Hz right now", ranks the risky slots better than the model does** (PR-AUC 0.264 against 0.201 to 0.252). The model gets the current frequency only as a lag plus a change, so it never sees the distance to the band edge directly. Giving it that distance, and a few other simple inputs, with steadier training settings, raises PR-AUC by about a third, to 0.335. The gain holds in every month of 2026 and on the live code path, which retrains every day.

## How it was tested

Three designs, all with the live Platt calibration on each model's own last 45 days:

- **fixed:** train 2024-11-04 to 2025-06-30, validation 2025 H2, test 2026 (the split of `notebooks/03_violation_baseline.ipynb`)
- **walk:** retrain at the start of each month of 2026 on everything before it
- **daily:** the live path, a new model for each day on everything before it, every 5th day from 2026-07-01 (35 days)

The metrics are PR-AUC (average precision, the right score for a 5% event), ROC-AUC, the Brier score (calibration and sharpness together; lower is better) and "top 5%", the share of the 5% riskiest-ranked slots that did have a violation. P(better) is the share of 300 day-block bootstrap resamples in which an addition's PR-AUC beat the live model's. It resamples whole days, since slots within a day are not independent.

## 1. One group of inputs at a time

Test 2026: 33,882 slots, base rate 4.6%.

| | fixed PR-AUC | P(better) | walk PR-AUC | P(better) |
|---|---|---|---|---|
| Live model | 0.201 | | 0.252 | |
| No model: \|frequency - 50\| now | **0.264** | | **0.264** | |
| No model: same slot, last 7 days | 0.071 | | 0.071 | |
| + current frequency, distance to the band edge | 0.222 | 0.99 | 0.250 | 0.37 |
| + slot within the hour | 0.174 | 0.00 | 0.262 | 0.93 |
| + violations in the last hour and day | 0.208 | 0.82 | 0.243 | 0.22 |
| + 7-day violation and out-of-band rates | 0.197 | 0.30 | 0.223 | 0.00 |
| + same slot on earlier days (1, 2 and 7 days back) | 0.221 | 1.00 | 0.277 | 1.00 |
| + the last hour's frequency minimum and maximum | 0.213 | 0.85 | 0.245 | 0.18 |
| + changes in thermal, hydro, gas and exchange | 0.170 | 0.00 | 0.245 | 0.17 |
| + all of the above | 0.271 | | 0.301 | |

Only "same slot on earlier days" helps clearly in both designs. The groups help more together than apart: with only one added, the trees still mostly split on the old inputs. The 7-day rates and the generation changes hurt.

## 2. Combinations and training settings (walk)

| | PR-AUC | ROC | Brier | Top 5% | P(better) | Trees kept |
|---|---|---|---|---|---|---|
| Live model | 0.252 | 0.813 | 0.0391 | 28.5% | | 3 to 71 |
| Picked four groups, live settings | 0.289 | 0.847 | 0.0378 | 32.9% | 1.00 | 6 to 57 |
| Live inputs, regularised | 0.260 | 0.838 | 0.0387 | 29.2% | 0.73 | 16 to 249 |
| All additions, regularised | 0.329 | 0.867 | 0.0366 | 34.7% | 1.00 | 14 to 289 |
| **Picked four, regularised** | **0.335** | 0.864 | **0.0366** | **35.4%** | 1.00 | 41 to 198 |
| Picked four, regularised, low and high frequency as two models | 0.292 | 0.856 | 0.0378 | 32.3% | 1.00 | |

"Picked four" is the live inputs plus current frequency, same slot on earlier days, the last hour's frequency range, and recent violations. "Regularised" means learning rate 0.03, 15 leaves, at least 200 slots per leaf, 70% of inputs and 80% of rows per tree, and L2 penalty 5.

**A defect in the live settings:** early stopping on average precision, at learning rate 0.05, stopped after 3 trees in February and 5 in June. A 5% event gives a noisy validation score, so the first small dip ends the training. The regularised settings never kept fewer than 41 trees with the picked inputs.

Splitting low and high frequency into two models made things worse: each side has half the events to learn from.

**A different target, the narrower 49.9 to 50.05 Hz band** (the one the dashboard's "time out of band" uses): it is broken in at least one of the next four slots 55% of the time, so it is a description of normal operation, not an alert. PR-AUC 0.748 to 0.753 against a 0.553 base rate, ROC 0.71: little to learn. Not worth a model.

## 3. By month (walk, PR-AUC)

| Month | Base rate | Live | New |
|---|---|---|---|
| 2026-01 | 1.1% | 0.053 | 0.165 |
| 2026-02 | 1.2% | 0.059 | 0.151 |
| 2026-03 | 3.6% | 0.254 | 0.353 |
| 2026-04 | 3.7% | 0.180 | 0.250 |
| 2026-05 | 3.5% | 0.204 | 0.374 |
| 2026-06 | 3.4% | 0.201 | 0.360 |
| 2026-07 | 6.2% | 0.231 | 0.290 |
| 2026-08 | 3.3% | 0.102 | 0.125 |
| 2026-09 | 9.1% | 0.453 | 0.457 |
| 2026-10 | 9.1% | 0.491 | 0.554 |
| 2026-11 | 6.0% | 0.253 | 0.283 |
| 2026-12 | 5.1% | 0.180 | 0.253 |

Better in all 12 months, by a lot in the quiet months, when the live model kept very few trees.

## 4. The live path

Retrained for each of 35 days from July 2026 (base rate 6.7%): PR-AUC 0.255 to 0.325, Brier 0.0566 to 0.0526.

## 5. What the new model leans on

Share of total gain, model trained to 2026-11-07: distance from 50 Hz 22%, distance to the band edge 17%, hour 6%, a violation in the same hour yesterday 6%, solar volatility 5%, frequency volatility 5%, the solar change 5%. Frequency persistence is the main signal. That fits what an excursion is: frequency drifts out over minutes, so a grid already near the edge is the one most likely to cross it.

## Recommendation (items 1 and 2 adopted 2026-12-23; see `study2_predict_notes.md`)

1. **Switch the live violation model to "picked four, regularised".** It is better in every design, every month and on the live path, and its probabilities are better calibrated (lower Brier). It needs the new inputs in `features.py`, the settings in `predict.py`, a rebuild of `study2_risk.csv` over its whole period (as on 2026-11-12, so the calibration chart does not mix two models), and new flag thresholds on the dashboard, which come from the 2025 H2 validation model.
2. **Show the one-line rule as a baseline on the Models tab.** "Distance from 50 Hz now" is the honest bar for this model to clear, as naive persistence is for the demand forecast. The live model does not clear it today; the new one does (0.335 against 0.264).
3. **Do not chase daily inputs further.** Weather, outages and the 7-day regime rates all made it worse (this audit and `study2_outband_notes.md`).

## The ramp-shock model (`--ramp`, added 2026-12-23)

Same walk-forward design, target `ramp_lead` (a slot-to-slot demand change over 3,500 MW in the next hour), test 2026, 33,882 slots, base rate 18.0%:

| | PR-AUC | ROC | Brier | Top 5% | P(better) |
|---|---|---|---|---|---|
| Live model | 0.721 | 0.900 | 0.0869 | 91.6% | |
| No model: share of the last 7 days with a ramp in this slot | **0.780** | 0.928 | 0.0663 | 94.0% | |
| + slot within the hour, time of day | 0.752 | 0.912 | 0.0818 | 94.0% | 1.00 |
| + current demand, ramp now, ramps in the last day | 0.742 | 0.908 | 0.0831 | 92.9% | 1.00 |
| + same hour on earlier days (1, 2 and 7 days back) | 0.837 | 0.946 | 0.0631 | 96.1% | 1.00 |
| + yesterday's demand change in each of the next four slots | 0.821 | 0.941 | 0.0677 | 97.5% | 1.00 |
| **All additions (adopted)** | **0.853** | 0.952 | 0.0603 | 97.7% | 1.00 |
| Live inputs, regularised | 0.720 | 0.902 | 0.0872 | 92.1% | 0.24 |
| All additions, regularised | 0.857 | 0.953 | 0.0593 | 97.8% | 1.00 |

The stopping problem did not affect this model (it kept 95 to 316 trees), but its inputs missed the schedule: ramps come at the same times each day (morning pick-up, the evening peak, the hour boundaries where schedules change), and the no-model rule beat it. Better in all 12 months (July 0.211 to 0.351, October 0.698 to 0.874); on the live path, 35 days from July, PR-AUC 0.721 to 0.858 and Brier 0.0849 to 0.0566. Adopted with the live settings: they score within 0.004 of the regularised ones, which once stopped at 4 trees.

## What was not tested, and might help

- **Higher-resolution frequency.** The SCADA series this project collects has one frequency value per 15-minute slot. Excursions build up over minutes, so a finer series, if one is published, would carry more of the signal than any new input at 15 minutes.
- **Real-time market prices.** The Indian Energy Exchange's real-time market clears in 15-minute blocks, and a scarce block should show in its price before it shows in frequency. Checked 2026-12-23: the market snapshot page shows every block from April 2022, the same day, but the site's terms of use allow personal, non-commercial use only and say that without IEX's express authorisation one must not download, copy, extract or distribute the content. A public repository and a Kaggle dataset would be distribution, so it is not scraped. It would need written permission from IEX first.

## Limits

- One test year (2026) of 15-minute data. The data start in November 2024, so the walk-forward models in early 2026 had barely a year to learn from.
- The bootstrap resamples days, but a month-long regime (September and October 2026 had twice the usual rate) still weighs heavily on any year's average.
- PR-AUC rewards ranking. An operator also needs a threshold; the dashboard's flag thresholds would have to be set again for a new model.

## Usage

```
python ML/Study2/violation_audit.py          # everything, about 30 minutes
python ML/Study2/violation_audit.py --quick  # walk-forward tables only
```

Every model uses `random_state=42`, `deterministic=True` and `force_row_wise=True`, so a rerun on the same data prints the same numbers (the one-off scratch runs it was built from gave identical figures). Data snapshot: `study2_scada.csv` through 2026-12-22.
