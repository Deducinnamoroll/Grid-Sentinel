"""
heat_response.py -- how much each extra degree adds to India's daily peak, by
year (added 2026-12-23). Prints only.

Each day is compared with the same weekday a week earlier: the change in peak
demand is regressed on the change in population-weighted mean temperature and
in rain. A week's difference removes the weekday and most of the slow growth.
Observed weather, April to June unless stated. Weeks in which demand moved by
15% or more (the 2020 lockdown, festivals) are left out. Errors allow for a
week of autocorrelation (Newey-West, 7 lags); 95% intervals.

This measures association, not cause, and one national temperature stands in
for a whole country.

Usage:
    python ML/Study1/heat_response.py     # a few seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from weather import national_weather

REPO = Path(__file__).resolve().parents[2]
SEASONS = {"April to June": (4, 5, 6), "July to September": (7, 8, 9), "October and November": (10, 11)}


def weekly_changes(peak, temp, rain, gap=7, limit=15):
    """Change on the same weekday a week before; `pct` is the peak's change in percent."""
    d = pd.DataFrame({"peak": peak, "temp": temp, "rain": rain}).asfreq("D")
    c = d - d.shift(gap)
    c["pct"] = 100 * (d["peak"] / d["peak"].shift(gap) - 1)
    return c[c["pct"].abs() < limit].dropna()


def slope(c, y="peak", x=("temp", "rain"), term="temp"):
    m = sm.OLS(c[y], sm.add_constant(c[list(x)])).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
    lo, hi = m.conf_int().loc[term]
    return m.params[term], lo, hi, m.pvalues[term]


def main():
    d = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")
    w = national_weather(pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"])).set_index("date")
    peak = d["max_demand_met_total_mw"]
    c = weekly_changes(peak, w["tmean_c"], w["precip_mm"])
    c = c[c.index >= "2019-01-01"]
    for name, months in SEASONS.items():
        print(f"\n{name}: added to the daily peak by each extra degree C")
        for y, g in c[c.index.month.isin(months)].groupby(lambda t: t.year):
            if len(g) > 40:
                a, b = slope(g), slope(g, "pct")
                print(
                    f"  {y}: {a[0] / 1000:.2f} GW ({a[1] / 1000:.2f} to {a[2] / 1000:.2f}), {b[0]:.2f}% ({b[1]:.2f} to {b[2]:.2f}); {len(g)} days"
                )
        q = c[c.index.month.isin(months)].copy()
        q["year"] = q.index.year - 2022
        q["trend"] = q["year"] * q["temp"]
        for y, unit, k in (("peak", "GW", 1000), ("pct", "points", 1)):
            t = slope(q, y, ("temp", "rain", "year", "trend"), "trend")
            print(f"  trend a year: {t[0] / k:+.2f} {unit} ({t[1] / k:+.2f} to {t[2] / k:+.2f}), p {t[3]:.2g}")
        t = slope(q[q.index.year != 2020], "peak", ("temp", "rain", "year", "trend"), "trend")
        print(f"  without 2020: {t[0] / 1000:+.2f} GW a year, p {t[3]:.2g}")


if __name__ == "__main__":
    main()
