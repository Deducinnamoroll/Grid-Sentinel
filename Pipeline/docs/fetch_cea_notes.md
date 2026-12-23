# Notes: Scrapings/fetch_cea.py

**Runs:** daily in `.github/workflows/daily_scrape.yml` ("Fetch CEA outage, hydro and coal reports")
**Writes:** `Dataset/cea_outages_daily.csv`, `Dataset/cea_hydro_daily.csv`, `Dataset/cea_coal_daily.csv`, `Dataset/cea_coal_monthly.csv`
**Source:** Central Electricity Authority daily reports on the [National Power Portal](https://npp.gov.in/publishedReports)
**Added:** 2026-12-23

---

## In plain English

NLDC's daily report says how much demand went unmet, but not why. Three CEA reports help answer that: how much coal, lignite and nuclear capacity was broken down or under maintenance, how full the big hydro reservoirs were, and how many days of coal the power stations had left. Each is published every day as an Excel file; this script reads the few numbers that matter and keeps them as daily series.

## Files

| File | From | One row per | Columns |
|---|---|---|---|
| `cea_outages_daily.csv` | 2019 | day and region (NR, WR, SR, ER, NER where reported, and `All`) | `planned_mw`, `forced_major_mw`, `forced_minor_mw`, `other_mw`: capacity of coal, lignite and nuclear units out on each kind of maintenance (sub-report 10) |
| `cea_hydro_daily.csv` | 2019 | day and reservoir (about 31) | `frl_m` (full reservoir level), `level_m`, `level_last_year_m`, `energy_frl_mu`, `energy_now_mu` (energy the stored water could generate, now and when full) (sub-report 6) |
| `cea_coal_monthly.csv` | April 2023 | month | all-India `capacity_mw`, `receipt_kt`, `import_kt`, `consumption_kt`, `closing_stock_kt`, and `days_of_stock` (closing stock over the month's average daily burn), from the "Total ALL INDIA" line of CEA's monthly coal statement (PDF). Added 2026-12-23 |
| `cea_coal_daily.csv` | mid-2024 | day | all-India `capacity_mw`, `plf_pct`, `normative_days`, `normative_stock_kt` (stock the norms require), `stock_indigenous_kt`, `stock_import_kt`, `stock_total_kt`, `stock_pct_normative`, `critical_plants`, `receipt_kt`, `consumption_kt` (the "Grand Total" row of the daily coal stock report) |

## Coverage after the first backfill (2026-12-23)

- Outages: 2,835 days from 2019-01-01 to 2026-12-21, none unreadable (the rest are days the portal does not have).
- Hydro: 2,563 days, 31 reservoirs. 18 files exist but have no reservoir table (for example 2020-11-24 to 2020-11-29); they are logged as UNREADABLE and left out.
- Coal: 900 days from mid-2024, none unreadable.
- Coal monthly: 40 months from 2023-04 to 2026-10. The portal has no file for 2025-10, 2025-11 and 2026-04 (404); 2026-11 was not yet up on 2026-12-23. Checked against each PDF's own million-tonne summary (May 2023: receipt 72.15 against 72.1 Mt, consumption 71.51 against 71.5 Mt).

Forced outages were tested as a predictor of the next days' frequency stress and did not help (see `study2_outband_notes.md`). All four series feed Study 3, what goes with unserved energy (`study3_shortage_drivers_notes.md`).

## Decisions worth knowing

- **Read by header text, not by column.** CEA added blank columns in later years, so positions moved (the outage report's "Planned Maintenance" is column 3 in 2019 and column 5 in 2026). In the coal report the merged header cells sit a column or two away from their values, so each value is taken from the span between its header and the next one; the three stock figures are taken in order and must satisfy indigenous + import = total, or the day is reported as unreadable.
- **The coal report only goes back to mid-2024 on the portal** (earlier dates return 404), and the monthly statement to April 2023: every month of 2022 and January to March 2023 return 404, and CEA's own site (cea.nic.in, Reports, Monthly, Coal Reports, archive) lists nothing older either. The 2022 shortage year therefore has no coal series from either source.
- **Two layouts of the monthly statement.** From 2024 its all-India line has 10 numbers; in 2023 it has 15 (allocation, opening stock, % of allocation received, and consumption split into domestic and imported). The parser picks the layout by the count and checks that the six receipt sources add up to the total receipt, or reports the month as unreadable.
- **A missing day is skipped, an unreadable one is reported.** The portal returns an HTML page for a day it does not have; that day is simply absent. A file that exists but does not parse is listed as UNREADABLE in the log so a layout change gets noticed, and does not stop the other days.
- **Coal, lignite and nuclear only** in the outage file. Hydro and gas outages are in separate sub-reports (7 and 10A) that are often empty.

## Usage

```
python Scrapings/fetch_cea.py                    # daily: last 10 days, any missing
python Scrapings/fetch_cea.py --from 2019-01-01  # backfill, resumable (stored days are skipped)
python Scrapings/fetch_cea.py --only coal        # one report
python Scrapings/fetch_cea.py --only coal_monthly  # monthly coal statements (every missing month from 2023-04)
```

The full backfill is about 6,000 small files and takes about an hour at the built-in pause between requests.
