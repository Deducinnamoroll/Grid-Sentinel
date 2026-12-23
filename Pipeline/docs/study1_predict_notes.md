# Notes: ML/Study1/predict.py

**Script:** `ML/Study1/predict.py`
**Purpose:** Daily inference for Study 1: produces the next day's national demand forecast (two days past the latest report, see "Horizon"), and maintains a running log of past forecasts vs. what actually happened. Built and wired into CI 2026-07-10, closing out the last deferred piece of Phase 3.

---

## In plain English

Every day, once the newest grid report has been downloaded and added to the dataset, this script asks "based on everything we know up to today, what will tomorrow's peak electricity demand be?", and writes that guess down. The next day, once the real number comes in, it goes back and checks how far off yesterday's guess was. Over time this builds up a track record of predictions vs. reality, which is useful both on its own (how good is the model, really?) and as an input signal for Phase 4's work (a demand forecast that's suddenly way off might itself be an early sign of grid stress).

---

## Why it retrains instead of loading a saved model

The roadmap originally flagged "how do we store a trained model artifact" (Git LFS? a GitHub release asset? commit it directly?) as an open decision. This script sidesteps that decision entirely: training the LightGBM baseline on the full `study1_daily.csv` history takes only a few seconds, so it just retrains from scratch on every run. No model file to version, no risk of a stale cached model quietly drifting out of date as new data arrives, the model is always trained on everything available as of today.

This is different from `03_baseline.ipynb`, which uses a fixed train/val/test split (2019-2022 / 2023 / 2024-2026) to *evaluate* how good the approach is on held-out data. `predict.py` isn't evaluating anything, it trains on every available day (with a 90-day tail held out purely for early stopping, not for scoring) to make the single best live prediction for tomorrow.

---

## What it does

1. Loads `Dataset/study1_daily.csv`, builds features via `ML/Study1/features.py` (`build_feature_table` + `make_next_day_target`, see that file's notes for why the target-shift ordering matters and the anchor bug that was fixed there).
2. The most recent row (today) has no target yet after the shift: that is the live input. Every earlier row with a known outcome becomes a training example.
3. Trains LightGBM with a 90-day validation tail for early stopping, predicts tomorrow, prints the forecast.
4. Reads the existing forecast log (`Dataset/predictions/study1_forecast.csv`), fills in `actual_mw`/`residual_mw` for any past row whose `target_date` now has real data in `study1_daily.csv`, appends today's new forecast (unless one for that date already exists, safe to rerun), and saves.

---

## Output: `Dataset/predictions/study1_forecast.csv`

| Column | Meaning |
|--------|---------|
| `prediction_made_date` | The latest data day used to make this forecast. CI actually runs one day later, when that day's report is published |
| `target_date` | The date being forecast (always `prediction_made_date + 2` since 2026-11-08; `+ 1` before) |
| `predicted_mw` | The forecast, in MW |
| `actual_mw` | Filled in once `target_date` arrives in `study1_daily.csv`; blank until then |
| `residual_mw` | `actual_mw - predicted_mw`, filled in alongside `actual_mw` |

Since 2026-12-23 each new row also has `model_version` and `logged_on`: see `model_versions_notes.md`.

---

## Verified 2026-07-10

- Live run against real data: forecast of 230,889 MW for the next day, well within the range of the preceding 10 days' actuals (225,600–251,114 MW), plausible, not a sanity-check failure.
- Idempotency: running twice on the same day does not duplicate the forecast row.
- Backfill logic: tested in isolation with a fabricated past prediction against a target date with real data: `residual_mw` computed correctly.

---

## CI wiring

Runs as a step in `.github/workflows/daily_scrape.yml`, after the daily scrape (needs fresh data) and before the commit step (so the forecast log lands in the same commit as the day's data update). Uses `continue-on-error: true`, a forecasting failure must never block the actual data from being committed; the log simply skips a day and catches up next successful run. Not pushed to Kaggle (it's a live application output, not part of the published dataset), Phase 5's dashboard is expected to read it directly from the GitHub repo.

---

## Usage

```
python ML/Study1/predict.py                      # forecast for tomorrow (daily CI)
python ML/Study1/predict.py --date 2026-10-05    # data through 2026-10-05 (forecasts 10-07)
python ML/Study1/predict.py --from 2026-09-30    # every day from there to the latest whose forecast is missing (--to caps it)
```

### Backfilling (added 2026-11-08)

Same reason as Study 2: days CI missed during the 2026-09-30 to 2026-11-05 outage have no forecast row. For each requested day the frame is cut at that day before features and training, so the forecast sees only data through that day. Actual and residual are filled in straight away because the target day is already in the data. Safe to repeat: a day whose forecast row exists is skipped. 35 days takes about 20 seconds.

Depends on `pandas`, `numpy`, `lightgbm` (added to CI's pip install list alongside the existing scraping dependencies).

---

## Horizon: two days past the latest report (changed 2026-11-08)

NLDC publishes day D's report during D+1 and CI runs at 16:00 IST, so the newest data on any run is yesterday's. Until 2026-11-08 the script forecast "latest + 1", which is today by the time it ran: published with two-thirds of the target day already gone. It now forecasts `latest + HORIZON_DAYS` (2), which is tomorrow on the day it is published. On 2026-11-08's run (data through 11-07) the forecast is for 11-09.

The target comes from `make_ahead_target()` in `features.py`, which matches target days by date so gaps in the data cannot mispair rows. Backtest cost, from that file's notes: MAPE 1.77% at one day, 2.52% at two days (naive persistence 2.44% and 3.12%).

**The log was rebuilt** at the new horizon so it does not mix two horizons: `python ML/Study1/predict.py --from 2026-07-08`, every forecast cut at its own data day as usual. 123 rows; 121 scored at 2.89% MAPE over 2026-07-10 to 2026-11-07. The old one-day log (104 rows, 1.89%) is in git history before this change.

**Date format fix:** rows appended to an empty log were written as `YYYY-MM-DD 00:00:00`; the script now always writes bare dates.

**Not changed:** Study 2's `study1_residual_mw` feature is built separately in `ML/Study2/features.py` from the one-day target, not from this log, so Study 2 is unaffected.

## Holiday correction (added 2026-11-09)

**Why:** the live forecast for Diwali 2026 (2026-11-08) was 219,919 MW against an actual 195,673 MW, a 12.4% miss. Diwali cuts national peak demand by 12 to 16% every year, and the model's calendar features (day of week, month, day of year) cannot place a festival that follows the lunar calendar. The three worst misses in the live log were all holidays (Diwali, Independence Day, and 14 Sep).

**What:** `HolidayCorrection` in `features.py`. After the model forecasts, the result is multiplied by `(1 + E[target day]) / (1 + E[made day])`, where E is the mean dip that day showed in past years. Each past occurrence is measured as demand against the mean of the same weekday one and two weeks either side. Days are keyed as -3 to +5 around Diwali (the dip lasts several days), else by gazetted holiday name from the `holidays` package (Holi or Dussehra win inside a combined name). 2020 is left out (lockdown); a key needs two past occurrences; only occurrences whose reference days were known on the made day count, so backfills see what the live run would have.

Measured effects (all years to 2026-11-08): Diwali -12.1%, Diwali+1 -14.6%, +2 -12.0%, +3 -7.8%, Holi -10.9%, Dussehra -9.0%, Independence Day -5.0%, Republic Day -4.3%, most others 0 to 3%, Christmas +2.9%.

**Backtest:** walk-forward, targets 2022-01-01 to 2026-11-08, 1,747 forecasts, retrained every 7 days with the live model's settings, training only on days whose outcome was known. MAPE:

| Days | Model alone | Holiday features in the model | Correction (shipped) |
|---|---:|---:|---:|
| All | 2.48 | 2.47 | 2.37 |
| No holiday on either end | 2.25 | 2.25 | 2.25 |
| Holiday at either end | 4.25 | 4.08 | 3.25 |
| Diwali/Holi/Dussehra target | 12.22 | 10.17 | 2.88 |
| Diwali window target | 5.67 | 4.90 | 2.92 |

Holiday features inside LightGBM (target-day and made-day holiday flags, major-festival flag, Diwali offset) were tried first and helped little: there are about four Diwalis in the training data and LightGBM will not split off fewer than 20 rows. A target-only correction (no made-day term) was also tried and lost on the deciding group (3.82% vs 3.25%), mainly two days after Diwali, when the model's anchor is the depressed Diwali day itself. The rule for choosing between the two was fixed before the comparison was run.

Live check with the shipped code: forecast made 2026-11-06 for Diwali gives 195,989 MW (model alone 219,919), actual 195,673. Logged forecasts made before this change were left as published.

**Limits:** regional festivals not on the central list (for example Ganesh Chaturthi, Pongal, Onam) get no correction, and the largest remaining misses are on days just after a holiday when the made day was the holiday.

## Regional forecasts: `predict_regional.py` (added 2026-11-10)

`ML/Study1/predict_regional.py` forecasts each region's daily peak (`max_demand_met_{nr,wr,sr,er,ner}_mw`) two days ahead with exactly the national setup: it calls `predict.train_and_predict` with `target_col` set to the regional column (lags, rolling features, delta target and holiday correction all follow that column; `build_feature_table` and `train_and_predict` gained a column argument whose default keeps the national forecast byte-identical, checked on the Diwali 2026 forecast). Log: `Dataset/predictions/study1_regional_forecast.csv`, one row per region per target day; same `--date`, `--from`, `--to` options; backfilled from 2026-07-08 to match the national log. CI runs it as step 5a.

Walk-forward backtest, targets 2024-01-01 to 2026-11-08, 1,039 forecasts per region, weekly retrain, holiday correction on. MAPE against two naive baselines (repeat the made day's value; same weekday one week before the target):

| Region | Model | Repeat made day | Same weekday last week |
|---|---:|---:|---:|
| NR | 3.91 | 4.19 | 6.49 |
| WR | 2.65 | 3.35 | 4.62 |
| SR | 3.53 | 4.91 | 5.80 |
| ER | 3.76 | 3.94 | 5.80 |
| NER | 4.96 | 5.64 | 5.93 |
| National (same run) | 2.33 | 3.13 | 3.80 |

The model beats both baselines everywhere; the margin is thin for ER and NER is the hardest region (smallest, most volatile). The dashboard's Models tab shows these backtest numbers next to the live MAPE from the log.

## State forecasts: `predict_states.py` (added 2026-11-12)

`ML/Study1/predict_states.py` forecasts each state's and UT's daily peak (`study3_states.max_demand_met_mw`) two days ahead with the national setup, through `predict.train_and_predict(target_col=...)`, holiday correction included (computed from each state's own history). It uses the dashboard's state names (`STATE_RENAME` and `_is_state` from `Pipeline/build_dashboard_data.py`; DD, DNH and DNHDDPDCL summed as "DNH and DD") and skips bulk consumers and DVC: 33 series. Log: `Dataset/predictions/state_forecast.csv`, one row per state per target day, same `--date`, `--from`, `--to` options; backfilled from 2026-09-12. CI runs it as step 5a2 (about 33 fits, roughly a minute on the runner).

Walk-forward backtest, targets 2026-01-01 to 2026-11-11, weekly retrain, holiday correction on, against two naive baselines (repeat the made day's value; the same weekday one week before the target):

| | Model | Repeat latest day | Same weekday last week |
|---|---:|---:|---:|
| Median APE, all states | 3.56 | 4.00 | 4.87 |
| Mean APE, all states | 5.16 | 5.96 | 7.20 |

By state (median APE), the model beats both baselines in 22 of 33, clearly so in Delhi (4.5 vs 5.6 and 8.8), Haryana, Chandigarh, Tamil Nadu, Goa and Sikkim. In the other 11 (Bihar, Punjab, Jharkhand, Andhra Pradesh, Madhya Pradesh, J&K and Ladakh, and several small NER states) it is level with or slightly behind simply repeating the latest day. The dashboard therefore shows each state's live error next to both baselines rather than claiming the model is better everywhere.

**Speed-up, same output:** `HolidayCorrection` used to test every day of the series (about 2,800) for a holiday key, about 2.3 s per construction, which mattered with 33 states per run. It now builds the roughly 20 keyed days a year once and looks them up; the constructor takes about 0.3 s. Keys and factors were checked identical on all 1,778 days from 2022-01-01 to 2026-11-13.

## 80% range (added 2026-12-23)

**What:** every national forecast now has `lower_mw` and `upper_mw`, an 80% range: the actual should fall inside on about four days in five. The half-width is the 80th percentile of the absolute percentage error over the log's last 180 scored forecasts whose actual was known on the made day (split conformal prediction). With fewer than 60 scored forecasts it falls back to 4.0%, the validation-year figure from `ML/Study1/backtest.py`. The forecast itself is unchanged.

**Why this method:** in the 2024 to 2026 backtest, conformal ranges (±4.0%) covered 82.7% of days with an average width of 17,801 MW, against 83.0% and 20,725 MW for LightGBM quantile models: as honest and 14% narrower, with no extra models to train.

**Older rows:** `fill_ranges` gives rows logged before this change their range the same way, from the errors known on their made day, so each is the range the live run would have shown. On the 152 scored forecasts from 2026-07-10 to 2026-12-21 the actual was inside on 123 (80.9%). The current half-width is 4.8%.

**Seasonal range (changed 2026-12-23, national only):** the half-width now comes from past errors whose target day fell within 45 days of the same time of year as the day being forecast (`SEASON_DAYS`), when at least 60 of them are known (`SEASON_MIN_ERRORS`); otherwise from the last 180 as above. **Why:** in `ML/Study1/paper_eval.py` part 4 (716 days from 2025, on rolling-origin forecasts) the last-180 range covered only 72% of April to June days, when demand and grid stress peak, because it was set mostly from the calmer winter months before; the seasonal range covered 84% then, 80.0% overall (against 78.4%), at almost the same width (5.88% against 5.77%). Its interval score was a little better but not significantly so (DM p 0.58), so this is a fix to when the range is honest, not a tighter range. Adaptive conformal (ACI) was also tried and was no better. Rerun after the regional-weather model went live (same day): rolling 72% in April to June, seasonal 80%, monthly coverage spread 10.4 against 9.2 points, width 5.91% against 5.84%; still not a significant score difference (p 0.25). **When it takes effect:** the live log starts in July 2026, so until it holds a year of errors (about mid-2027) the seasonal window rarely has 60 and the range is the same as before; on 2026-12-23 both give ±4.8%. Existing rows keep their ranges. Regional and state ranges stay last-180 (not tested seasonally, and their logs are shorter).

**Dashboard:** the Models tab's forecast chart shades the range and states how often the actual has landed inside it.

**Regions and states (added 2026-12-23):** their logs have the same `lower_mw` and `upper_mw`, set the same way per region or state, but with no default: an area with fewer than 30 scored forecasts (`AREA_RANGE_MIN_ERRORS`) gets no range rather than a guessed one. On the logs as they stood on 2026-12-23, 615 of 770 regional rows and 1,881 of 2,904 state rows have a range, and the actual was inside on 81.2% of regional and 87.1% of state forecasts (state ranges are still wide, since their logs are short). The regional and state panels shade the band too.

## Weekday bias correction (added 2026-12-23)

The model over-forecast Sundays by 1.5% on average in 2024 to 2026, every year, and under-forecast Tuesdays by 1.4%: a Sunday forecast is made from a Friday's peak and a Tuesday one from a Sunday's. `weekday_correction()` divides the national forecast by 1 + half the mean signed error of the model's last 26 forecasts for the same target weekday whose actual was known on the made day (needs at least 4, else no correction). It brought the backtest error from 1.88% to 1.80% (DM p < 0.0001) and the rolling origin from 1.84% to 1.81% (p 0.006); the full table is part 8 of `study1_paper_eval_notes.md`.

The log gained a column, `model_mw`: the forecast before the correction. The bias is measured on `model_mw` (or on `predicted_mw` for rows from before the change, which had no correction), so the correction never feeds on itself. On 2026-12-22's log the factors were 1.0044 for Sundays (forecast lowered by 0.44%), 0.9958 for Tuesdays and 0.9921 for Thursdays. Since the same day the regional and state forecasts are corrected too (`predict_regional.py`, `predict_states.py`, each logging `model_mw`): in `paper_eval.py` part 5c it helped all 5 regions (median 3.37% to 3.17%) and 18 of 22 states (4.30% to 4.22%). Left out: J&K and Ladakh and Telangana, which it made significantly worse (`WEEKDAY_SKIP`), and the states without weather, which the test did not cover.

## State festivals: tested, not used (2026-12-23)

**Question:** the holiday correction uses India's central gazetted list. Would state festivals (Ganesh Chaturthi, Pongal, Onam, Durga Puja, Bihu and so on) help the regional and state forecasts?

**Test:** `HolidayCorrection(series, subdivs=[...])` adds the holidays of those states from the `holidays` package (`STATE_SUBDIVS`, `REGION_SUBDIVS` in `features.py`). `python ML/Study1/backtest.py --festivals` applies the central and the central-plus-state correction to the same frozen model's forecasts, 2024 onward. Three versions were tried: every state holiday; only major festivals; and every state holiday but counted only if each past year agrees it is a dip of 3% or more.

**Result (the last version, the best of the three):** the national forecast got worse (2.35% to 2.45%), and so did three of the five regions (north 4.20% to 4.29%). Among states, 14 got better and 10 worse, and the overall change was a few hundredths of a point either way. A few states gained clearly (Tamil Nadu 3.91% to 3.76%, Gujarat 4.43% to 4.26%, Puducherry 4.63% to 4.55%), but picking those on the test set would flatter them.

**Decision:** the live forecasts keep the central list. State holidays are noisy: many are commemorative days with no dip, and with two to six past years of each, the estimated dip is mostly noise. The option stays in the code so the test can be rerun as years accumulate.

## Weather (added 2026-12-23)

**What:** the national model now also gets the weather: the target day's national temperature, feels-like maximum, humidity, rain, solar radiation and degree days, and each one's change from the made day (`ML/Study1/weather.py`). It trains on observed weather (`Dataset/weather_daily.csv`) and, when forecasting, is given the one-day-ahead weather forecast of the target day (`Dataset/weather_forecast_d1.csv`), which `Scrapings/fetch_weather.py` logs in the step before this one.

**Why:** in the 2024 to 2026 backtest (`ML/Study1/backtest.py`), with only the weather forecast a live run would have, MAPE fell from 2.35% to 1.94%, and in April to June from 2.74% to 2.02%. Details in `study1_weather_backtest_notes.md`.

**Regional weather and festival windows (added 2026-12-23):** the national model also gets each region's maximum temperature, its change from the made day, and rain (`weather.MODEL_VARS`), and the holiday correction keys the days around Holi, Dussehra and both Eids as it does Diwali's (`features.NATIONAL_WINDOWS`). Backtest 1.94% to 1.88% (DM p 0.0075); rolling origin 1.87% to 1.84%, better in every year. Regional and state forecasts are unchanged. Evidence: `study1_paper_eval_notes.md`, part 7.

**Fallback:** if either weather file is missing, or there is no forecast for the target day, the run prints so and forecasts without weather, as before.

**Regions and states (added 2026-12-23):** `weather_for(states)` builds the same features from just that area's states, energy-weighted as before: each region from its member states, each of the 22 states with a weather point from its own. Areas without a point (the small north-eastern states, for example) forecast without weather. In the backtest (part 4 of `backtest.py`) weather cut the error in all five regions (the north's from 4.06% to 3.39%) and in 19 of 22 states (median 4.72% to 4.30%); it was used for all 22 rather than dropping the three that got worse (Jharkhand, Kerala, Madhya Pradesh), since picking states on the test set would flatter the result.

**Range:** the conformal range uses the log's own last 180 errors, which until about June 2027 are mostly from the model without weather. The range will be a little wider than needed (the backtest suggests ±2.9% with weather against ±4.1% without) and narrows by itself as weather-model errors replace them.

## Blend, `national-v2`, `regional-v2`, `states-v2` (added 2026-12-23)

Every demand forecast is now the plain average of two models trained on the same rows: the LightGBM above, and a ridge regression in which today's peak and last week's count differently for each weekday (`features.weekday_lags`, after Clements, Hurn and Li 2016). In the backtest the national error went from 1.82% to 1.69%, and walk-forward from 1.81% to 1.69%; it was better in all 5 regions and all 33 states; tables and cautions are in `study1_blend_eval_notes.md`.

- **Weekday correction:** it now counts only errors made by the same version, since the blend's weekday bias is about half the LightGBM's. It has nothing to work with until four forecasts for a weekday are scored, about a month. Without it the blend scored 1.71%, so little is lost.
- **Range:** still from all logged errors, so it will be slightly too wide until enough of the blend's own errors replace the older ones.
- **Missing days:** the ridge is trained only on days with every input. If the forecast day is missing one, the LightGBM is used alone and the run says so.
