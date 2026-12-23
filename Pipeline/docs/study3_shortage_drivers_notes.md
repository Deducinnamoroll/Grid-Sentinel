# Notes: ML/Study3/shortage_drivers.py

**Runs:** by hand (not in CI); the dashboard's effect chart holds its results as constants
**Reads:** `Dataset/study1_daily.csv`, `Dataset/cea_coal_monthly.csv`, `Dataset/cea_coal_daily.csv`, `Dataset/cea_outages_daily.csv`, `Dataset/cea_hydro_daily.csv`, `Dataset/weather_daily.csv`
**Writes:** nothing; prints its results
**Added:** 2026-12-23

---

## In plain English

India still leaves some demand unserved: 6,530 MU in 2022, 411 MU in 2025, 1,995 MU in 2026 so far. NLDC reports how much, but not why. This study lines the shortage up against four things that could explain it: how much coal the power stations held, how much coal, lignite and nuclear plant was broken down, how full the hydro reservoirs were, and how hard demand was pushing (heat, and the day's peak against the past year's highest). It answers two questions separately, because the drivers move at different speeds.

## Method

- **Month to month (part 1).** About 40 months from April 2023, the first month CEA's monthly coal statement is available. Average daily shortage as log(1 + MU/day) against days of coal stock, forced outages (GW), reservoir storage (% of full), cooling degree days and demand pressure, all standardised, by ordinary least squares. Intervals: 90%, from a moving-block bootstrap with 6-month blocks (2,000 resamples), since neighbouring months are not independent.
- **Day to day (part 2).** 2019 onward. Every driver and the shortage are de-meaned within their calendar month, so what is left is how a day differs from the rest of its month; slow movers (coal stock, capacity added over years, the season) cancel out. Same model; the bootstrap resamples whole months.
- **Demand pressure** is the day's peak as % of the highest peak of the previous 365 days. It stands in for how close demand runs to what the system has managed to serve, since there is no daily available-capacity series.

## Results (run 2026-12-23)

Change in energy not served for a one standard deviation rise in each driver (90% interval):

| Driver | Month to month (39 months) | Day to day (2,305 days) |
|---|---|---|
| Coal stock (1 SD = 4.9 days) | **-49%** (-60% to -37%) | drops out (no within-month variation) |
| Hydro storage (1 SD = 22 points of full) | **-27%** (-42% to -11%) | +4% (0% to +9%) |
| Demand pressure (1 SD = 3.6% of the year's peak, daily) | +20% (-1% to +56%) | **+44%** (+36% to +53%) |
| Forced outages (1 SD = 4.1 GW, daily) | -3% (-16% to +20%) | **+17%** (+12% to +22%) |
| Heat (1 SD = 0.7 cooling degree days, daily) | -4% (-23% to +21%) | **+15%** (+9% to +20%) |

- **Coal is the slow driver.** The 5 months with under 12 days of coal stock (September and October 2023; August to October 2026) averaged 11.4 MU/day of shortage; the other 34 averaged 4.0 (median 2.1). Spearman correlation of monthly shortage with coal days: -0.69.
- **Day to day, it is demand, heat and breakdowns.** Within a month, a day whose peak runs one SD closer to the year's record carries 44% more shortage; one SD more plant on forced outage, 17% more; one SD hotter, 15% more.
- **Daily coal stock (from mid-2024) adds nothing within the month** (+0.3%, interval -10% to +6%): it moves too slowly for a within-month test to see. That is why part 1 exists.
- **Forced outages look protective month to month** (raw Spearman -0.47). That is confounding: outage levels and shortage both trended over 2023 to 2026 for unrelated reasons. With the other drivers in the model the effect is near zero, and within the month, where trends cancel, it is clearly positive.
- **Hydro within the month is slightly positive** (+4%). Reservoirs fill during the monsoon, when plant outages and humid heat also rise within the month; read it as noise around zero.

## Limits

- Association, not cause. Some shortage is load shed by choice (power is dear on the exchange, or a distribution company cannot pay), and none of these data show that.
- 39 months is a small sample for five drivers; the intervals say so. The coal finding is the only month-to-month result that holds with room to spare.
- No coal data covers 2022, the worst shortage year (see `fetch_cea_notes.md`), so the study cannot test the best-known coal crisis.
- All-India only. Shortage is concentrated in a few states; a state-level version would need state coal and outage data CEA does not publish daily.

## Dashboard

Reliability tab, "What goes with unserved energy": monthly shortage against coal stock (built by `build_reliability` in `Pipeline/build_dashboard_data.py` from `cea_coal_monthly.csv`, so it updates daily), and the effects above as a dot-and-interval chart. The effects are constants in `dashboard/src/components/ShortageDrivers.jsx`; rerun this script and update them together.

## Usage

```
python ML/Study3/shortage_drivers.py
```

About 30 seconds. The bootstrap is seeded (42), so reruns on the same data give the same numbers.
