# Notes: ML/model_versions.py

**Used by:** `ML/Study1/predict.py`, `predict_regional.py`, `predict_states.py`, `ML/Study2/predict.py`
**Added:** 2026-12-23

---

## In plain English

The models keep changing, so an average over a whole forecast log mixes several of them. Each new row in `Dataset/predictions/` now says which version made it, so every version can be scored on its own.

## The two columns

- `model_version`: `national-vN`, `regional-vN`, `states-vN` or `risk-vN`. One risk label covers both the violation and the ramp-shock model.
- `logged_on`: the date (IST) the row was written.

Rows from before the labels have neither. They were not filled in afterwards: they come from several earlier models, and some were rebuilt, including the whole risk log on 2026-12-23.

## Reading the logs for a prospective test

- **Demand forecasts** (national, regional, state) count as made in advance only if `logged_on` is before `target_date`. A row backfilled with `--from` or `--date` carries the label but fails that check.
- **Risk scores are not made in advance.** The day's timeline is computed after its report is published, the day after. Each score uses only data up to its own slot and a model trained on earlier days, so it is a fair out-of-sample test, but it was not published before the event. Say so wherever the two are reported together.

## Limits

- The daily retrain on new data is not a new version. The label names the method, not the fitted model.
- If the weather forecast is missing, the demand models fall back to running without weather under the same label. The run's log says so; the row does not.
- Nothing raises the number automatically. It has to be done with the change.

## When a model changes

Raise its number in `MODEL_VERSIONS`, add a row below, commit, and tag that commit with the label.

| Label | From | What it is |
|---|---|---|
| `national-v1` | 2026-12-23 | LightGBM on the change from the made day, national and regional weather, holiday correction with festival windows, weekday correction, seasonal range |
| `regional-v1` | 2026-12-23 | Same recipe per region with that region's weather, no festival windows, weekday correction, rolling range |
| `states-v1` | 2026-12-23 | As regional; weather for 22 states, weekday correction for those except J&K and Ladakh and Telangana |
| `risk-v1` | 2026-12-23 | Violation model with the distance-to-band inputs; ramp-shock model with the daily-schedule inputs; both calibrated on the last 45 days |
| `national-v2` | 2026-12-24 (first forecast) | The average of v1's LightGBM and a ridge regression with a separate lag effect per weekday (`study1_blend_eval_notes.md`). The weekday correction counts only v2's own errors, so it starts about a month in; the range still uses all versions' errors. The rule for missing days came one commit after the tag, before v2's first forecast |
| `regional-v2`, `states-v2` | 2026-12-24 (first forecast) | The same average for every region and state (`blend_eval.py --areas`); weekday correction as for `national-v2` |
| `risk-v2` | 2026-12-24 (first day logged) | Violation model with the usual shape of the hour added (`study2_shape_audit_notes.md`). The ramp-shock model is unchanged: its scores under v2 are identical to v1's |
