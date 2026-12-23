"""
rule_change_2022.py -- what happened to India's frequency when deviation charges
stopped depending on it (added 2026-12-24). Prints only.

States and generators pay for drawing or supplying power off schedule. On
5 December 2022 new rules cut the link between that charge and grid frequency; an
interim order brought a link back in February 2023. This measures the share
of the day in the normal band (49.90 to 50.05 Hz) and how far states drew below
schedule, against eight years of days.

1. The 28 days after against the 28 days before, ranked against every other date.
2. The same step with season, trend, demand, shortage, renewables, hydro and
   outages held constant, for three periods after the change.
3. States: change in net drawal against schedule, 8 weeks each side, compared
   with the same weeks a year earlier.

Limits: one event, no country to compare with, and other causes in the same week
cannot be excluded.

Usage:
    python ML/Study2/rule_change_2022.py     # a few seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import wilcoxon

REPO = Path(__file__).resolve().parents[2]
CHANGE = pd.Timestamp("2022-12-05")
PERIODS = {"rules without the link, to 7 Feb 2023": ("2022-12-05", "2023-02-07"),
           "link brought back, 8 Feb to Jun 2023": ("2023-02-08", "2023-06-30"),
           "a year later, Jul 2023 to Jun 2024": ("2023-07-01", "2024-06-30")}


def step(x, days=28, least=20):
    """Mean of the `days` from each date on, minus the mean of the `days` before it."""
    r = x.asfreq("D").rolling(days, min_periods=least).mean()
    return (r.shift(-(days - 1)) - r.shift(1)).dropna()


def rank(j, date, away=35):
    """How many dates at least `away` days from `date` had a step as large, of how many."""
    far = j[abs(j.index - date) >= pd.Timedelta(days=away)]
    return int((far.abs() >= abs(j[date])).sum()), len(far), far.loc[far.abs().idxmax()], far.abs().idxmax()


def table(n):
    """Time in the normal band and the things that could move it, by day."""
    x = pd.DataFrame({"y": n["freq_pct_499_5005"], "energy": n["energy_met_total_mu"] / 100, "shortage": n["energy_shortage_total_mu"],
                      "renewables": (n["wind_gen_total_mu"] + n["solar_gen_total_mu"]) / 10, "hydro": n["hydro_gen_total_mu"] / 100,
                      "outages": n["outage_total_total_mw"] / 1e4})
    k = 2 * np.pi * x.index.dayofyear / 365.25
    for j in (1, 2):
        x[f"s{j}"], x[f"c{j}"] = np.sin(j * k), np.cos(j * k)
    return x


def without_known_causes(n):
    """Time in the band minus what season, demand, shortage, renewables, hydro and outages predict.
    The prediction is learned without December 2022 to June 2023."""
    x = table(n).dropna()
    a = sm.add_constant(x.drop(columns="y"))
    out = (x.index < CHANGE) | (x.index > "2023-06-30")
    return x["y"] - sm.OLS(x["y"][out], a[out]).fit().predict(a)


def held_constant(n, first, last):
    x = table(n)
    x["t"] = np.arange(len(x)) / 365
    x["t2"] = x["t"] ** 2
    for name, (a, b) in PERIODS.items():
        x[name] = ((x.index >= a) & (x.index <= b)).astype(float)
    x = x[first:last].dropna()
    return sm.OLS(x["y"], sm.add_constant(x.drop(columns="y"))).fit(cov_type="HAC", cov_kwds={"maxlags": 28})


def state_change(net, energy, date, weeks=8, least=20):
    """Per state above `least` MU a day: change in net drawal, % of its energy, across `date`."""
    w, day = pd.Timedelta(weeks=weeks), pd.Timedelta(days=1)
    a, b = slice(date - w, date - day), slice(date, date + w - day)
    big = energy[a].mean() > least
    share = lambda s: 100 * net.loc[s, big].sum() / energy.loc[s, big].sum()
    return (share(b) - share(a)).dropna()


def main():
    n = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date").sort_index()
    s = pd.read_csv(REPO / "Dataset/study3_states.csv", parse_dates=["date"])
    net, energy = (s.pivot_table(index="date", columns="state", values=c) for c in ("od_ud_mu", "energy_met_mu"))

    print("1. 28 DAYS AFTER 5 DECEMBER 2022 MINUS THE 28 BEFORE (points of the day)")
    for c, name in (("freq_pct_499_5005", "in the normal band"), ("freq_pct_above_5005", "above it"), ("freq_pct_below_499", "below it")):
        j = step(n[c])
        k, of, most, at = rank(j, CHANGE)
        print(f"  {name}: {j[CHANGE]:+.1f}; as large on {k} of {of} other dates; largest elsewhere {most:+.1f} on {at.date()}")

    j = step(n["freq_pct_499_5005"])
    print("  largest falls when no date is given:", ", ".join(f"{d.date()} {v:+.1f}" for d, v in j.nsmallest(4).items()))
    r = step(without_known_causes(n))
    k, of, most, at = rank(r, CHANGE)
    print(f"  with known causes removed: {r[CHANGE]:+.1f}; as large on {k} of {of}; largest elsewhere {most:+.1f} on {at.date()}")

    print("\n2. TIME IN THE NORMAL BAND, OTHER THINGS HELD CONSTANT (points, 95% interval)")
    for a, b in (("2019-01-01", "2026-06-30"), ("2021-06-01", "2024-06-30")):
        r = held_constant(n, a, b)
        print(f"  days from {a} to {b} ({int(r.nobs)}, R2 {r.rsquared:.2f})")
        for name in PERIODS:
            lo, hi = r.conf_int().loc[name]
            print(f"    {name}: {r.params[name]:+.1f} ({lo:+.1f} to {hi:+.1f})")
    print("  plain monthly averages:", {str(k): round(v, 1) for k, v in n["freq_pct_499_5005"]["2022-10":"2023-08"].groupby(n["freq_pct_499_5005"]["2022-10":"2023-08"].index.to_period("M")).mean().items()})

    print("\n3. STATES AGAINST THEIR SCHEDULE")
    total = 100 * net.sum(axis=1) / n["energy_met_total_mu"]
    w = pd.Timedelta(weeks=8)
    print(f"  all states, % of energy: {total[CHANGE - w:CHANGE - pd.Timedelta(days=1)].mean():+.2f} before, {total[CHANGE:CHANGE + w - pd.Timedelta(days=1)].mean():+.2f} after")
    for d in (CHANGE, CHANGE - pd.DateOffset(years=1)):
        x = state_change(net, energy, d)
        print(f"  across {d.date()}: {(x < 0).sum()} of {len(x)} states moved towards drawing less than scheduled; median {x.median():+.2f} points, Wilcoxon p {wilcoxon(x).pvalue:.3f}")
    x = state_change(net, energy, CHANGE).median()
    other = [state_change(net, energy, d).median() for d in pd.date_range("2019-04-01", "2026-06-01", freq="14D") if abs(d - CHANGE) > 10 * w / 8]
    print(f"  a median this low on {sum(v <= x for v in other)} of {len(other)} other dates two weeks apart")
    x = state_change(net, energy, pd.Timestamp("2023-07-10"))
    print(f"  across 2023-07-10, when frequency recovered: {(x < 0).sum()} of {len(x)} moved towards drawing less; median {x.median():+.2f}")
    q = pd.DataFrame({"band": n["freq_pct_499_5005"], "net": total}).dropna()["2022-07":"2024-06"].resample("7D").mean()
    print(f"  week by week, July 2022 to June 2024: correlation of time in the band with net drawal {q.corr().iloc[0, 1]:+.2f}, of their weekly changes {q.diff().corr().iloc[0, 1]:+.2f}")


if __name__ == "__main__":
    main()
