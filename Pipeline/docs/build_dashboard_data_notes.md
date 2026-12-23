# Notes: build_dashboard_data.py

**Script:** `Pipeline/build_dashboard_data.py`
**Purpose:** Precompute the small JSON files the dashboard (`dashboard/`) loads, one per dashboard tab, from the full datasets and the two model prediction logs.

---

## In plain English

The dashboard is a static website with no server behind it, so anything it shows has to be sitting in a file the browser can download. The real datasets are far too big for that (the 15-minute SCADA table alone is 70 MB once its daily columns are joined back on). This script reads the big files once, works out exactly the numbers each chart needs (monthly averages, the latest day, a 365-day summary per state, and so on), and writes them out as six small files, one for each tab of the dashboard. A visitor only downloads the file for the tab they open.

---

## When to run

CI runs it every day in `.github/workflows/daily_scrape.yml` (step "Build dashboard data"), right after the two `predict.py` steps, and commits everything under `dashboard/public/data/`. Run it by hand only when changing what a tab shows:

```
python Pipeline/build_dashboard_data.py
```

It takes about 15 to 20 seconds locally. Most of that is reloading the SCADA file and retraining the three models for feature importance. The Study 1 retrain uses the same two-day target as `ML/Study1/predict.py` (`make_ahead_target(horizon=2)`, since 2026-11-08), so its importances describe the live model. Since 2026-12-23 it also gets the live model's weather inputs (`weather.MODEL_FEATURES`, from `weather_daily.csv`), so weather shows in the chart as it does in the forecast. All three importance charts give each input's share of total gain (`gain_share`) since 2026-12-23, not its split count: counts favour inputs with many distinct values and hid what the risk models lean on most.

---

## Inputs

| File | Used for |
|------|----------|
| `Dataset/study1_daily.csv` | Overview, Power flows, Renewables, Reliability |
| `Dataset/study1_hourly.csv` | Era 1 monthly ramp table (Overview) |
| `Dataset/study2_scada.csv`, joined with `study1_daily.csv` by `study2_io.load_study2()` (since 2026-11-10, see `study2_io_notes.md`) | Duck curve (Renewables), EDA findings and feature importance (Models) |
| `Dataset/study3_states.csv` | States |
| `Dataset/predictions/study1_forecast.csv` | Models: forecast and accuracy |
| `Dataset/predictions/study2_risk.csv` | Models: risk timeline, calibration, anomaly log |

---

## Outputs (`dashboard/public/data/`)

| File | Approx. size | Contents |
|------|--------------|----------|
| `overview.json` | 77 KB | `latest` (last two days of the slim daily columns), `history` (date, peak demand, RES share since 2019), `era1Monthly`, `era2CorridorCorr` |
| `states.json` | 76 KB | `totals` (latest day), `entities` (one summary per state/UT/grid entity over the last 365 days), `months` + `history` (monthly peak, average daily energy, average daily shortage per entity) |
| `flows.json` | 108 KB | `daily` (7 corridor nets + 4 country nets), `irMonthly`, `xbMonthly` (import and export per country), `irLatest`, `xbLatest` |
| `renewables.json` | 47 KB | `monthly` (solar, wind, hydro, RES, total, shares), `yearly`, `regional` (last 365 days), `duck` (average 15-min profile per month), `records` |
| `reliability.json` | 148 KB | `daily` (FVI, frequency bands, forced outage, shortage), `outageMonthly`, `shortageMonthly` (by region), `yearly` |
| `models.json` | 281 KB | `forecast`, `risk` (grouped by day), `calibration`, `featureImportance`, `hourDowHeatmap`, `monthSeasonality`, `solarHourRates`, `resShareFindings` |

**Added 2026-11-10** (all five previously unused groups of columns):

| Key | In | Contents |
|-----|----|----------|
| `dayIndex` | `overview.json` | months available and first/last day for the day view; the data itself is in `days/YYYY-MM.json` |
| `days/YYYY-MM.json` | own files, about 140 KB each | every SCADA day's 96 slots: thermal, hydro, gas, nuclear, solar, wind, others, demand (MW) and frequency (Hz), plus `storageOut` and `storageIn` (pumped hydro and battery discharge and charging, MW) on days NLDC reports them (from 2026-05-06 and 2026-06-01; left out of a day with none). Bad days are dropped as in Study 2. A month file is rewritten only when its content changes, so a daily run touches only the current month |
| `regions` | `states.json` | monthly peak and average daily energy per region, plus each region's share and growth over the last 365 days and the latest day's max demand, evening peak and shortage at the evening peak |
| `drawal` | `reliability.json` | monthly mean of each region's net over/under-drawal (`ie_odud_*`), and per state over the last 365 days: total and net deviation from schedule, share of days over-drawn, largest over-drawal (`max_od_mw`) |
| `peakTiming` | `renewables.json` | monthly averages of the peak inside and outside solar hours, share of days the solar-hour peak was higher, shortage in each window (from 2023-05; months under 10 days dropped), and per month the count of days the national peak fell in each hour (SCADA reports, from 2024-11) |
| `regionalForecast` | `models.json` | the regional forecast log (`Dataset/predictions/study1_regional_forecast.csv`) |

**Added 2026-12-22** (computed in `dashboard_insights.py`, see `dashboard_insights_notes.md`):

| Key | In | Contents |
|-----|----|----------|
| `records` | `overview.json` | seven daily records since 2019 with the latest day's rank and each day the record was broken |
| `summary` | `overview.json` | a few plain-English sentences about the latest day |
| `calendar` | `reliability.json` | per day since 2019: peak as a % of that year's peak, % of the day frequency was out of band, MU unserved |

**Added 2026-12-23:** `coalShortage` in `reliability.json`: per month from 2023-04, days of coal stock at power stations (`Dataset/cea_coal_monthly.csv`) and the month's average daily energy not served. Null if the coal file is missing. Drawn by the Reliability tab's "What goes with unserved energy" panel, with Study 3's effects (`study3_shortage_drivers_notes.md`).

The reported time of the national peak was checked against the 15-minute SCADA demand: same hour on 83% of days, the rest on a neighbouring hour.

Every file has an `asOf` date. Before 2026-11-08 the script wrote one `dashboard.json` (~2.5 MB) that every visitor downloaded in full; the script now deletes that file if it finds it.

**Format choices that keep the files small:**
- Long series are columnar: `{"date": [...], "demand": [...]}` instead of a list of `{date, demand}` objects, so key names are not repeated thousands of times. The frontend turns them back into rows (`zipColumns` in `dashboard/src/lib/data.js`).
- Values are rounded to what the charts can show (MW to whole numbers, percentages to 2 decimals, probabilities to 4).
- The risk log is grouped by day as parallel arrays (`t`, `v`, `r`, `av`, `ar`), about a fifth of its old size. `expandRisk` in `data.js` rebuilds the original rows so `RiskPanel` and `AnomalyLog` did not need changing.
- JSON is written without spaces and with `allow_nan=False`, so a stray NaN fails the build instead of producing a file browsers cannot parse.

---

**Added 2026-12-23:** `stateForecast[state].backtest` in `states.json`, from `ML/Study1/area_results.json` (written by `blend_eval.py --areas --write`): the live recipe's 2024 to 2026 backtest error for all 33 states and UTs, naive persistence's, and `beatsNaive` (significant after Holm adjustment over 38 areas). The States tab shows the backtest line under each state's forecast and, where `beatsNaive` is false (only Tripura), a note to treat the forecast as a rough guide. Rerunning with `--write` updates the file, and the next dashboard build picks it up.

## Decisions worth knowing

**Monthly series are per-day averages, not sums.** The current month is always partial; a monthly sum would show a fake dip at the end of every chart. Averages compare fairly.

**Corridor sign convention.** `ir_<a>_<b>_net_mu` is import minus export from region A's side, so a negative value means power flowed from A to B. This was checked against the parser (`_xls_parse_ir_line` reads the IR-Line sheet's import/export columns for the named pair) and against the physics: WR to SR, ER to SR and ER to NR show up as large daily exports from the first region, as expected. The dashboard flips the sign so "A to B" is positive. `Dataset/data_dictionary.xlsx` describes the columns the same way (fixed 2026-11-08; it used to say "positive = net import by the destination region").

**Cross-border sign.** `xb_net_<country>_mu` is import minus export from India's side: positive means India imported.

**State names.** `study3_states.csv` uses short labels (HP, MP, UP, `J&K(UT) & Ladakh(UT)`). The script maps them to full names. DD and DNH were separate rows until 2022-05-31 and the merged `DNHDDPDCL` row from 2022-06-01; all three become "DNH and DD", summed per day, so the merged UT has one continuous history. Summing the two pre-merger peaks slightly overstates that UT's pre-2022 peak demand, which is acceptable for a small UT.

**States vs grid entities.** DVC, AMNSIL, BALCO, Essar steel, RIL JAMNAGAR and the `Bulk Consumer_*` and `Railways_*` rows are flagged `isState: false`. They have no shape on the map and are listed in their own table.

**Year-on-year growth** is energy over the last 365 days against the 365 days before. It is left blank unless both windows have at least 360 reported days, so an entity that started reporting recently (the bulk-consumer rows began in 2026) does not show a meaningless jump.

**Calibration** uses every logged risk prediction that has a known actual outcome. Predictions are split into ten equal-size groups by predicted probability, then the mean predicted risk is compared with the observed event rate in each group. Precision and recall are reported at each classifier's VAL-selected best-F1 threshold, the same threshold the Anomaly Log uses. These are live, out-of-sample numbers, not the training-time validation scores.

**Duck curve** uses the Era 3 frame after `drop_bad_days()` (the same cleaned frame the EDA findings use), so known-broken SCADA days do not distort the monthly averages. Net demand (`demand - solar - wind`) is computed in the browser.

---

## Source-data fixes (formerly display-only guards)

Until 2026-11-08 `_load_daily()` blanked two kinds of bad values for the dashboard only: `share_res_pct` where it disagreed with `gen_res_mu / gen_total_mu * 100` by more than 1 point (8 days, e.g. 2024-03-12 read 96.8%), and `freq_fvi` above 5 (2021-03-02 read 49.215). Both turned out to be errors in NLDC's own reports, not parser slips. They are now fixed in the parsers (`_reconcile_daily()` in `Scrapings/parse_psp_*.py`) and in the published CSVs, and `Pipeline/validate.py` fails if either comes back, so the guards were removed. See `Pipeline/docs/parse_psp_pdf_xls_notes.md` for the per-day evidence.

The Era 1 table and the RES-share findings in `models.json` read the corrected CSV, so their `share_res_pct` means move slightly for months that held a corrected day (June, August and November 2022 in Era 1; the ramp-reversal within-month correlations change in the fourth decimal). They may no longer match the notebooks' saved outputs to the last digit until the notebooks are re-run.

---

## Known issues

None open.

**Violation bar (changed 2026-12-23):** the Models tab compares the violation model with `carried_forward_rule`, the best rule without a model that `shape_audit.py` found, instead of distance from 50 Hz. It carries the current frequency forward by its usual change over the next four slots. On the live log to that date it scores 0.355 against 0.302 for the old rule and 0.368 for the model.
