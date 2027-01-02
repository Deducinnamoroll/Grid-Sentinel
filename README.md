# Grid-Sentinel: Stress Monitoring for India's Power Grid

A live monitor and research project for the Indian national grid, built on seven years of the National Load Despatch Centre's (NLDC) daily Power System Position reports. Every day's report is downloaded, parsed and validated into four public datasets (daily, hourly, 15-minute SCADA and state level). Two LightGBM models retrain on that data every run: a demand forecast, and a 15-minute risk score for frequency violations and sudden ramps. A six-tab dashboard shows the latest grid state, a state map, inter-regional and cross-border power flows, renewables, reliability, and how well the models have actually done.

Built with Python, LightGBM, React and Recharts on public NLDC data, with GitHub Actions running the daily pipeline, Vercel hosting the dashboard and Kaggle publishing the datasets.

> **What it's for:** see how India's grid behaved yesterday and over the last seven years in one place, and test one research question with real data: as monitoring got finer and renewables grew, did grid stress become easier or harder to predict?

**Live dashboard:** [grid-sentinel-vm.vercel.app](https://grid-sentinel-vm.vercel.app/)
**Dataset on Kaggle:** [halcyonvector/india-power-grid-nldc-daily-psp-reports](https://www.kaggle.com/datasets/halcyonvector/india-power-grid-nldc-daily-psp-reports)

![Overview tab: 1 January 2027 on the grid, with each source stacked every 15 minutes under that day's sky, and the reading for each source below](docs/screenshots/overview.png)

![States tab: India map of energy by state over the last 365 days, with Maharashtra's record and monthly peaks beside it](docs/screenshots/states.png)

<sub>Screenshots taken on 2 January 2027, with data through 1 January 2027.</sub>

---

## Disclaimer

Grid-Sentinel is an independent student project. It is **not affiliated with NLDC or Grid-India, not an operational tool and not a source of truth for the state of the grid.** Figures are parsed from NLDC's published reports, which arrive the afternoon after the day they describe, so nothing here is real time. The forecasts and risk scores are research baselines; see Honest Limitations.

---

## Findings

- **Rising renewable share goes with more grid stress at 15-minute resolution**, after controlling for season, once SCADA-level data exists (Nov 2024 on). This is a granular result for the Indian grid that complements, rather than restates, macro-level policy findings.
- **Inter-regional corridor flow acts as stress relief, not a stress cause**: a moderate negative correlation with next-day frequency instability.
- **Stress has a day-of-week split**: Sunday has the week's highest frequency-violation rate but its lowest ramp-shock rate, consistent with thinner online reserves on a low-demand day.
- **The ramp-shock classifier is strong** (PR-AUC 0.746 against a 0.177 base rate, about 4.2x lift); **the frequency-violation classifier is real but modest** (PR-AUC 0.154 against 0.031, about 5.0x lift). That gap suggests the two are different phenomena, not two views of one.
- **The weekday bias comes from forecasting ahead, not from the weekday alone.** Repeating the backtest 1 to 7 days ahead moves the bias to different weekdays each time, and at 7 days, where a forecast starts from the same weekday it predicts, the spread between weekdays falls from 0.83 points to 0.04.
- **Ramps can be seen coming two hours out; frequency excursions fade within the hour.** Naming the exact slot, ramp skill hardly falls from 15 to 120 minutes ahead (PR-AUC 0.81 to 0.78, given the target slot's own history). Without knowing the usual shape of each hour, the violation model drops from 0.32 to 0.14 by 30 minutes; given it, it scores 0.43 at 15 minutes, 0.28 at 30 and 0.20 at 60. For the live question, any event in the next hour, both models beat their no-model rules even when nothing is wrong yet (violation 0.250 against 0.170, ramp 0.830 against 0.757).
- **India's grid frequency jumps up on the hour, every hour of the day.** Over 761 days from November 2024, the reading on the hour averaged 38 mHz above the readings 15 minutes either side, from 15 mHz at 15:00 to 71 at 09:00, and the daily average was above zero on every day. Readings above 50.2 Hz were 2.6 times as likely on the hour as at other times. India's grid operator described these hourly spikes in 2017 (see the [CERC expert group report](https://cercind.gov.in/2018/Reports/50%20Hz_Committee1.pdf)); this measures them, and shows they are still there. Hours when demand dips more have bigger jumps, but dips explain only about a tenth of the average jump. Measured the same way on the same days, Europe's frequency jumps up at some hours and down at others, and by half as much since its power market moved to 15-minute trading in October 2025; India's never points clearly down. That was tested with rules fixed before looking, and three of four ways of reading the European data agree (the fourth is unclear).
- **Knowing that jump makes the warnings better.** Adding the usual frequency of the coming slots took the violation model from 0.333 to 0.371 in the 2026 walk-forward test (any event in the next hour), ahead of the best no-model rule (0.324). At exactly 15 or 30 minutes, one line of arithmetic with the same shape does about as well as the model.
- **Storage has taken over part of coal's winter morning climb.** Between the small hours and 8 am the grid climbs about 47 GW in December. Coal did 70% of it in 2024 and 2025 and 45% in 2026: 10.7 GW less than its usual share (7.3 to 14.7), while storage supplied 11.8 GW of the climb. Coal's day did not get flatter: it ran higher at night, when storage was charging, and just as low at midday. This is one December, and the same method was off by up to 6 GW in a check on last winter. The coal shortage of autumn 2026 does not explain it: that was worst in October, before the gap opened. Three predictions for 2027 were fixed in advance in `ML/Study2/coal_morning.py`.
- **A 2022 rule change was followed by the sharpest loss of frequency control in eight years.** On 5 December 2022 the charge for drawing power off schedule stopped depending on frequency. Time in the normal band fell by 20 points in 28 days, more than around any of 2,792 other dates, and by 21 with season, demand and shortage held constant. The link came back in two steps, on 28 December and 8 February, and the gap narrowed to 14 points after the first and 7 after the second. Asked for the best pair of dates with none given, the data pick 28 December exactly and 13 February. The earlier level returned only in July. A finer link added in September 2024 brought no visible jump. The regulator [reported the drop itself](https://cercind.gov.in/2023/orders/1-SM-2023.pdf), and its [expert committee](https://www.cercind.gov.in/2024/reports/DSM-Expert-Committee-Report-Final-with-Appendix.pdf) studied it; the comparison and the stepwise recovery are measured here. One event, so other causes cannot be excluded.
- **In weeks when need stays high, coal now covers much less of it.** On evenings from June to December, coal added 0.51 GW for each extra GW in high weeks of 2026, against 0.83 a year earlier. Hydro with storage added 0.30 (0.07) and gas 0.20 (0.07), although gas is only 2% of supply. For high days within a week coal's part hardly changed: 0.70 against 0.75. So coal is still the everyday answer, and others now carry more of the longer stretches. In December alone coal showed no real change, so this may not last.
- **The loss came from coal units that were out and no longer came back.** In 2025, for each extra GW in a high week, 0.71 GW of coal capacity that had been out returned. In 2026 it was 0.05. Units already running were worked harder, but that made up less than half the loss. The stated reason for each unit being out, read from 818 daily reports, shows how thin the reserve was: units standing by because they were not needed averaged 2.8 GW in 2026, against 5.0, 5.1 and 11.9 in the three years before. In weeks that followed one with under 3 GW standing by, coal covered 0.71 GW of each extra GW, against 0.97 in other weeks. Low standby is only part of the story: 2023 and 2024 had little too, and coal still covered 0.90. Government orders that made some plants run in 2026 do not explain the change.
- **India's storage runs by the clock, and the clock is set quite well.** Evenings that needed 24 GW more got 0.35 GW more from storage. Even so, it cut the evening's highest need by 84% of the most its energy and power allowed. Planning on last week's evenings would have cut up to 0.7 GW more (0.56 to 0.81) with the same energy, before network and plant limits.
- **Part of India's peak demand is now storage filling up.** Grid-India counts pumped hydro and battery charging inside "demand met". Taking it out lowers the daily peak by 1.6 GW on average in June 2026 and 4.5 GW (2.1%) in November, more than this project's average forecast error. In December the effect at the peak fell to 1.7 GW as charging moved into the night: 41% of it fell between 22:00 and 06:00, against 1% in June. Storage ran one cycle a day in summer and two by December, when it also filled overnight and emptied into the morning peak. An estimate from the shape of night demand, right to about 0.7 GW a month where it can be checked, suggests storage was already charging at night last winter, before the figures were published, so part of this is seasonal. Published discharge exceeds charging in August and September, which storage alone cannot do, so that column is an upper limit.
- **Demand ramps follow the clock.** Ranking slots by how often the same slot had a ramp in the last week, with no model, beat the first ramp-shock model (PR-AUC 0.780 against 0.721 on 2026). Given that history and yesterday's demand changes over the next hour, the model reaches 0.853, better in every month.
- **The best warning of a frequency excursion is how close frequency already is to the edge.** Ranking slots by distance from 50 Hz, with no model at all, beat the first violation model (PR-AUC 0.264 against 0.252 on 2026). Adding that distance, the last hour's frequency range and whether the same hour went wrong on earlier days, with steadier training, lifted it to 0.335, better in every month. On the live log (July to December 2026, 6.4% base rate) the model now scores 0.368 against 0.313 before and 0.302 for that rule. A stronger rule, which also carries frequency forward by its usual change at that hour, scores 0.355; the dashboard uses it as the bar.
- **A tested and falsified hypothesis**: ramp shocks do not precede frequency violations more often than chance. Reported as a dead end rather than left out.
- **A methodology bug was found and fixed**: operating thresholds had been chosen on the test set, which inflated several operating-point metrics. They are now chosen on the validation set and the figures above are the corrected ones.
- **Solar has moved the daily peak but not the shortage**: in winter the day's highest demand comes in solar hours on nearly every day, yet in 41 of 44 months since May 2023 more demand went unmet outside solar hours.
- **Unserved demand peaked in 2022 and has returned in 2026**: 87 days in 2022 left 20 MU or more of demand unserved (6,530 MU over the year), against 2 days in 2025 and 36 so far in 2026.
- **The live demand forecast averages about 2.8% error** over 152 logged forecasts (July to December 2026), scored daily against what actually happened.
- **Each degree now moves the peak by twice as many GW as in 2019, but by about the same share.** In April to June an extra degree C went with 3.45 GW more peak demand in 2019 and 7.33 GW in 2026, in line with the [IEA's estimate](https://www.iea.org/commentaries/staying-cool-without-overheating-the-energy-system) that the effect doubled by 2024. In percent it shows no clear trend, near 3% a degree.
- **Weather cuts the forecast's error by about a fifth.** With only the weather forecast a live run would have, national and for each region, and festival windows around Holi, Dussehra and Eid, the 2024 to 2026 backtest error fell from 2.35% to 1.88%, and in the April to June air-conditioning season from 2.79% to 2.05%. Regional weather alone took it from 1.94% to 1.89%: national averages hide local heat and storms. The model also ran 1.5% high on Sundays and 1.4% low on Tuesdays (a Sunday forecast starts from a Friday); taking out half of each weekday's recent bias brings the error to 1.80%.
- **The forecast beats standard baselines, and every part of it earns its place.** On 1,061 test days it beat a seasonal ARIMA (2.14%), a ridge regression on the same inputs (2.32%) and naive persistence (3.13%), and dropping the weather, the holiday correction or the weekday correction makes it worse; every gap passes a Diebold-Mariano test at p < 0.001. Retrained every 28 days instead of once, it scores 1.81%, no better than the single model.
- **Two different models average out each other's errors.** A published fix for the weekday bias, a linear model with a separate lag effect per weekday, does about as well as the LightGBM here (1.73% against 1.82%). Their plain average is better than either: 1.69%, better in every year, and 1.64% against Grid-India's 2.40% on the days below. It also beat the LightGBM alone in all 5 regions and all 33 states and UTs, none of which were used to choose it (34 of the 38 pass at 5% after correcting for multiple testing). It has been the live forecast since 24 December 2026.
- **The forecast holds its own against the grid operator's.** On the 719 days Grid-India published the error of its own day-ahead peak forecast (2024 to January 2026), ours, made a day earlier, averaged 1.77% (before the blend) against Grid-India's 2.40% and was closer on 66% of days, a gap a Diebold-Mariano test puts well past chance (p < 0.0001). Grid-India's figure is self-reported and its forecast is made later, so read this as on par or slightly better, not a clean win.
- **The forecast's 80% range is honest**: the actual fell inside it on 123 of 152 live days (81%).
- **Weather helps the regional and state forecasts even more.** In the same backtest, it cut error in all five regions (the north's from 4.06% to 3.39%) and in 19 of 22 states (median 4.72% to 4.30%); the gain is significant in all five regions and in 15 states after correcting for testing 27 areas. With weather alone, seven states with steady day-to-day peaks did not clearly beat simply repeating the latest day; with the two-model average only Tripura does not. The weekday correction helps here too: all five regions (median 3.37% to 3.17%) and 18 of 22 states.
- **Low coal stock goes with unserved demand.** In the 5 months since April 2023 when power stations held under 12 days of coal (September and October 2023, August to October 2026), 11.4 MU/day went unserved on average, against 4.0 in the other 34 months. Month to month, one standard deviation more coal stock (4.9 days) goes with about half the shortage (90% interval 37% to 60% less). From one day to the next within a month, it is demand running close to the year's record, heat and plant breakdowns that carry more shortage.
- **State festivals did not improve the forecasts.** Adding each state's holidays to the holiday correction made the national and three regional forecasts slightly worse and left the states mixed, so the live forecasts keep the central list.
- **Daily inputs cannot anticipate frequency stress.** Neither weather nor CEA's daily forced outages improved the frequency-violation model or a daily time-out-of-band forecast, which no model got meaningfully past a 30-day average (4.40 against 4.43 points of the day).

---

## Features

### Overview
- A plain-English summary of the latest day: the peak and how it compares with earlier days, the generation mix, any record set, time in the frequency band against the past year, and demand left unserved
- Latest published peak demand, renewable share, time in the normal frequency band and generation mix
- Records since 2019 for peak demand, energy, solar, wind and renewable share, plus the worst days for shortage and frequency, each with the days the record was broken and where the latest day ranks
- A day on the grid, which opens the tab: generation by source, demand, frequency and storage every 15 minutes for any day since November 2024, drawn under a sky that follows that day's solar output
- Historical explorer from 2019 on, with the three research eras: ramp trend against renewable share (2019 to 2022) and corridor stress correlation (2023 to Oct 2024)

### States
- India map coloured by energy, peak demand, growth against the prior year or shortage, with the chosen state's own record beside it and every state ranked below
- The latest day's demand as tiles sized by state, grouped by region
- The five regional grids: share of energy, growth, peaks and evening-peak shortage, with monthly history since 2019
- Monthly trend for any state, UT or grid entity since 2019, plus entities that have no map shape (DVC, Railways, bulk consumers)
- Two states compared head to head over the last 365 days, and month by month as actual values or indexed to 2019

### Power flows
- A map of the latest day's flows between the five regions and with the neighbours, each band drawn to scale
- Daily net energy over each inter-regional corridor since 2023
- Cross-border exchange with Bhutan, Nepal, Bangladesh and Myanmar by month

### Renewables
- The duck curve from live SCADA: average 15-minute net demand for any month
- Solar, wind and hydro generation and share since 2019
- When the peak happens: the daily peak inside and outside solar hours, the shortage in each, and the hour the national peak was reached each month

### Reliability
- A stress calendar: every day since 2019 as a stripe, a row per year, coloured by peak against that year's peak, time with frequency out of band, or demand left unserved
- Time in each frequency band, frequency variation index, forced outages and energy not served, by region and by year
- What goes with unserved energy: monthly shortage against coal stock at power stations, and the size of each driver's effect with its interval
- Grid discipline: each region's and state's over- and under-drawal against schedule

### Models
- Next-day demand forecast against actuals, with an 80% range and how often the actual landed inside it, daily error and a trailing 7-day MAPE
- Weather in the demand forecast: the day-ahead weather forecast for 23 states, weighted by each state's electricity use
- Peak forecasts for each of the five regions, with each region's own weather, an 80% range, and live and backtest accuracy against naive baselines
- Peak forecasts for each of 33 states and UTs (22 with their own weather), with an 80% range once a state has 30 scored forecasts, shown under the state trend with live error next to two naive baselines
- Holiday correction for the forecast: scales it by the dip the same holiday showed in past years, which cut festival-day error from 12.2% to 2.9% in a 2022 to 2026 backtest
- 96-slot risk timelines for frequency violations and ramp shocks, calibrated daily so the stated risk matches observed rates, with a calibration check that shows whether it is honest

### Pipeline
- Four NLDC datasets and seven supporting ones updated daily, validated on every append and published to Kaggle with per-column descriptions
- Self-healing: a 90-day scan fills any missed days once a fault is fixed, and a daily watchdog run fails loudly on bad data or a stall of more than 5 days

### Dashboard UX
- Each tab is its own code chunk and data file; the first tab loads alone and the others prefetch while the browser is idle
- The current tab stays on screen while the next one loads, with a sliding highlight and a crossfade that holds the page still, and motion respects reduced-motion settings
- Lower sections are built as they near the screen, in cards already close to their final height, so the page does not jump

---

## Data Source

All data comes from NLDC / Grid-India's [daily PSP reports](https://grid-india.in/en/reports/daily-psp-report), published as PDFs until about 2023 and as XLS files since. Each report covers the previous calendar day. The source is published under India's National Data Sharing and Accessibility Policy (NDSAP).

| File | Rows | Cols | Period | Granularity |
|------|------|------|--------|-------------|
| `study1_daily.csv` | 2,812 | 144 | Dec 2018 to present | 1 row per day |
| `study1_hourly.csv` | 46,728 | 151 | Jan 2019 to Apr 2024 | 1 row per hour |
| `study2_scada.csv` | 69,756 | 166 | Nov 2024 to present | 1 row per 15-min block |
| `study3_states.csv` | 104,580 | 11 | Dec 2018 to present | 1 row per state/UT/entity per day |

Counts as of 19 November 2026; they grow daily.

Supporting data, collected daily into `Dataset/` and published to Kaggle with the rest:

| File | Rows | Period | Source | What it holds |
|------|------|--------|--------|---------------|
| `weather_daily.csv` | 67,712 | Dec 2018 to present | [Open-Meteo](https://open-meteo.com/) archive (ERA5), CC BY 4.0 | Daily temperature, feels-like maximum, humidity, rain, solar radiation and wind for one load centre in each of 23 states (97.4% of energy met) |
| `weather_forecast_d1.csv` | 41,285 | 2022 to present | Open-Meteo previous runs and forecast API | The same, as forecast one day ahead: what the live demand forecast is given |
| `cea_outages_daily.csv` | 15,044 | 2019 to present | [CEA daily reports](https://npp.gov.in/publishedReports) | Coal, lignite and nuclear capacity on planned and forced outage, by region |
| `cea_hydro_daily.csv` | 79,453 | 2019 to present | CEA daily reports | Level and stored energy of 31 major hydro reservoirs |
| `cea_coal_daily.csv` | 900 | mid-2024 to present | CEA daily coal stock report | All-India coal stock at power stations, days of stock and critical plants |
| `cea_coal_monthly.csv` | 40 | Apr 2023 to present | CEA monthly coal statement | All-India coal receipt, consumption, closing stock and days of stock; nothing older is published |
| `gridindia_forecast_error_daily.csv` | 1,128 | Oct 2023 to present | [Grid-India forecast error notes](https://grid-india.in/en/operations/demand-forecast-error-daily) | Grid-India's own day-ahead and real-time forecast error, the benchmark for ours |

The comparison with Europe uses 98 days of 1-second grid frequency from [Energy-Charts](https://www.energy-charts.info) (Fraunhofer ISE, CC BY 4.0), reduced to quarter-hours in `ML/Study2/europe_frequency_15min.csv`.

Counts as of 23 December 2026. Each scraper's notes are in `Pipeline/docs/` (`fetch_weather_notes.md`, `fetch_cea_notes.md`, `fetch_gridindia_forecast_notes.md`). In this repository `study2_scada.csv` is stored with 23 columns, without the 143 daily columns it shares with `study1_daily.csv`, to stay under GitHub's file size limit. Kaggle has the full 166-column file, and `Pipeline/study2_io.py` rebuilds it locally. Column-level documentation, known gaps and the dataset license are in [Dataset/README.md](Dataset/README.md) and `Dataset/data_dictionary.xlsx`.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Download | Python, `requests`, Playwright fallback, run daily by Windows Task Scheduler |
| Parsing and validation | Python, `pandas`, `pdfplumber`, `openpyxl`, `xlrd` |
| Models | LightGBM, scikit-learn; notebooks developed on Google Colab |
| Pipeline | GitHub Actions (parse, validate, predict, commit, publish) |
| Dashboard | React 19, Vite, Tailwind CSS, Recharts, deployed on Vercel |
| Distribution | Kaggle, pushed by the workflow with the Kaggle CLI |

---

## Prerequisites

- Python 3.11 or later
- Node.js 20 or later (for the dashboard)
- For the daily download only: Playwright with Chromium (`pip install playwright` then `playwright install chromium`)

---

## Quick Start

```bash
pip install pandas openpyxl pdfplumber requests urllib3 xlrd numpy scikit-learn lightgbm
```

Run the dashboard locally against the committed data:

```bash
cd dashboard
npm install
npm run dev
```

### Rebuilding the data

```bash
python Pipeline/build_all.py              # full rebuild of all four datasets from Dataset/Raw
python Pipeline/validate.py               # checks to run after any rebuild
python Pipeline/build_dashboard_data.py   # regenerate dashboard/public/data/*.json
```

### Daily update

```bash
python Scrapings/update_live.py --scan    # parse any raw files not yet in the CSVs (last 90 days)
python ML/Study1/predict.py               # demand forecast
python ML/Study2/predict.py               # 15-minute risk timeline
```

Both predict scripts accept `--date`, or `--from` and `--to`, to backfill past days.

---

## Project Structure

```
Grid-Sentinel/
├── Dataset/              Published CSVs, data dictionary, Kaggle metadata, prediction logs
│   └── Raw/              Raw NLDC reports, pushed daily by the local scheduler
├── Scrapings/            Download scripts and the per-dataset parsers
├── Pipeline/             Full rebuild, validation, data dictionary, dashboard data, Kaggle metadata
│   └── docs/             One notes file per script: what it does, why, and its history
├── ML/
│   ├── Study1/           Demand forecast: features, daily predict script, notebooks
│   ├── Study2/           Violation and ramp-shock classifiers: features, predict script, notebooks
│   └── Study3/           What goes with unserved energy: coal stock, outages, hydro, heat
├── dashboard/            React dashboard (one component per tab), deployed on Vercel
├── Reference/            External hourly load data used for study1_hourly
├── docs/screenshots/     Images used in this README
├── run_download.bat      Entry point for the Windows Task Scheduler job
└── .github/workflows/    daily_scrape.yml
```

---

## Architecture

```
Windows Task Scheduler (local PC, daily)
  └─ Scrapings/local_download.py
       downloads any missing reports from the last 7 days, pushes them to Dataset/Raw/
            │
            ▼
GitHub Actions: daily_scrape.yml (runs on that push)
  ├─ update_live.py --scan      parse, append, validate (exit 2 stops the commit)
  ├─ fetch_weather.py, fetch_cea.py, fetch_gridindia_forecast.py
  │                             supporting data; a failure never blocks the NLDC data
  ├─ Study 1 and Study 2 predict, logs to Dataset/predictions/
  ├─ build_dashboard_data.py    per-tab JSON for the dashboard
  ├─ commit to main  ──────────►  Vercel deploy hook  ──►  dashboard
  ├─ kaggle_metadata.py + kaggle datasets version  ──►  Kaggle
  └─ alarms: fail the run on a validation error, a crash, or data older than 5 days
```

The download runs on a local PC because GitHub's runners cannot fetch NLDC's files. A scheduled run of the same workflow at 10:30 UTC acts as a watchdog: it reaches the stale-data check, so a stopped scheduler turns the run red within about 5 days.

### Configuration

The workflow needs three repository secrets: `KAGGLE_USERNAME`, `KAGGLE_KEY` and `VERCEL_DEPLOY_HOOK`. A manual run (`workflow_dispatch`) accepts `date`, `scan`, `lookback_days`, `backfill_from` and `publish_kaggle` (`yes`, `no` or `check`).

---

## Validation

Correctness is checked in code and on the data itself:

- `tests/` (pytest, run in CI on every parser change): one real NLDC report per format era, from 2019 PDFs to the current layout, is parsed and compared with the committed datasets, and a day is re-appended to copies of the datasets and must come back byte-identical
- `Scrapings/report_guard.py` flags any new report label or sheet, and any column that goes empty or to zero, on the day it happens
- `update_live.py` validates each append (duplicate dates and keys, null-rate jumps) and refuses to commit on failure
- `Pipeline/validate.py` runs the full checks after a rebuild, against the known-gap list in `Pipeline/known_gaps.json`
- The incremental append path was verified byte-identical to a full rebuild for all three daily datasets
- The forecast and risk logs score every prediction against the actual outcome, and the Models tab shows the result

---

## Honest Limitations

- **New data depends on one PC being on.** The scheduler catches up the last 7 days when it next runs, but a longer outage needs a manual run.
- **Not real time.** NLDC publishes each day's report the following afternoon, so the dashboard is at least a day behind.
- **The frequency-violation classifier is modest** (PR-AUC 0.368 on the live log against a 6.4% base rate, and only a little above the no-model rule's 0.302). Daily weather, CEA outage data and daily regime rates did not improve it (see `Pipeline/docs/study2_outband_notes.md` and `study2_violation_audit_notes.md`). Its stated risk used to run at about half the real rate as violations rose in autumn 2026; since 2026-11-12 both risk scores are calibrated daily on the last 45 days, which brought October's average predicted violation risk from 3.9% to 8.2% against 9.1% observed. A sudden change in the event rate still takes a few weeks to show up in the calibration.
- **Weather is one point per state**, at its main load centre, and 11 small states and UTs have none, so their forecasts run without it. Open-Meteo's free tier is for non-commercial use.
- **The worst forecast days are mostly unexplained by national data.** The worst 5% of days carry a third of the squared error; holidays, odd starting days and Sundays are measurably harder, but national average weather rarely shows the local storm or heat behind a miss (`Pipeline/docs/study1_paper_eval_notes.md`).
- **Holidays come from the central gazetted list.** State festivals were tested and did not help (too few past years of each to estimate its dip), and the day after a holiday is still the hardest to forecast.
- **The shortage study shows association, not cause**, and its coal data starts in April 2023: CEA publishes nothing older, so the 2022 shortage year cannot be tested. Some shortage is load shed by choice, which none of the data show.
- **Source gaps.** `study1_daily` and `study1_hourly` have 69 root-caused missing dates (mostly duplicate NLDC republishes in 2020, plus a few archive gaps). `study2_scada` has 17 dates with no rows (PDF-only days) and 3 corrupted days dropped before training.
- **Coverage varies by era.** Inter-regional line and cross-border columns exist only from about 2023, and the hourly load source ends in April 2024.
- **Format changes break parsing until mapped.** When NLDC added new entities on 30 Sep 2026, validation stopped the pipeline until they were mapped. The workflow now turns red when that happens instead of staying green.

---

## Suggested Future Features

- [x] Recalibrate the frequency-violation risk score so its stated probability matches observed rates (2026-11-12)
- [x] State-level demand forecasts from `study3_states` (2026-11-12)
- [x] A small unit-test suite for the parsers, with one fixture report per format era (2026-11-12)
- [x] Weather in the national demand forecast, and an 80% range on it (2026-12-23)
- [x] Weather and ranges for the regional and state forecasts (2026-12-23)
- [x] Test state festival calendars in the holiday correction (2026-12-23: did not help, not used)
- [x] Study what goes with unserved demand, using CEA coal, outage and hydro data (2026-12-23)
- [ ] A state-level shortage study, if state coal or outage data becomes available
- [x] Check and tune the dashboard layout on phones (2026-11-23)

---

## Author

**Sagnik**

GitHub: [@HalcyonVector](https://github.com/HalcyonVector)

**Abhirami**

GitHub: [@menaegerie](https://github.com/menaegerie)

---

## License

Code is MIT licensed. See [LICENSE](./LICENSE). The published dataset has its own terms; see [Dataset/README.md](Dataset/README.md#license).
