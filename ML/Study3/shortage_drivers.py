"""
shortage_drivers.py -- Study 3: what goes with unserved demand?

NLDC's daily report gives the energy India could not supply (energy shortage,
MU). This study asks which of four things moves with it, using data the
pipeline already collects:

  coal      days of coal stock at power stations, from CEA's monthly coal
            statement (Dataset/cea_coal_monthly.csv, from April 2023) and,
            for the daily check, CEA's daily coal report (from mid-2024)
  outages   coal, lignite and nuclear capacity on forced outage, GW (CEA
            daily sub-report 10, from 2019)
  hydro     reservoir storage as % of storage at full level (CEA sub-report 6)
  demand    heat (energy-weighted cooling degree days, Open-Meteo) and the
            day's peak as % of the highest peak of the previous 365 days,
            a proxy for how close demand runs to what the system has served

Two parts, because coal data is short and everything trends:

  1. Monthly, April 2023 onwards (about 40 months). Average daily shortage
     against days of coal stock, forced outages, hydro storage, heat and
     demand pressure, as an ordinary least squares fit on log(1 + MU/day)
     with standardised drivers. Intervals come from a moving-block bootstrap
     (6-month blocks, 2,000 resamples), since neighbouring months are not
     independent. Also a plain split: months under and over 12 days of coal.
  2. Daily, within the month, 2019 onwards. Each driver and the shortage are
     de-meaned within their calendar month, so slow movers (coal stock,
     capacity added over years, the season) drop out and what is left is
     day-to-day: does a hotter day, or a day with more plant out, carry more
     shortage than other days of the same month? Same model, bootstrap by
     resampling whole months.

This is association, not cause: shortage is partly a choice (load shed when
power is dear or a discom cannot pay), and none of these data show that.

Usage:
    python ML/Study3/shortage_drivers.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "ML" / "Study1"))
from weather import national_weather  # noqa: E402

rng = np.random.default_rng(42)
N_BOOT = 2000


def load_daily() -> pd.DataFrame:
    d = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).set_index("date").asfreq("D")
    o = pd.read_csv(REPO / "Dataset/cea_outages_daily.csv", parse_dates=["date"])
    o = o[o.region == "All"].set_index("date")
    h = pd.read_csv(REPO / "Dataset/cea_hydro_daily.csv", parse_dates=["date"])
    h = h.groupby("date")[["energy_now_mu", "energy_frl_mu"]].sum()
    wx = national_weather(pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"])).set_index("date")
    c = pd.read_csv(REPO / "Dataset/cea_coal_daily.csv", parse_dates=["date"]).set_index("date")
    df = pd.DataFrame(
        {
            "shortage_mu": d["energy_shortage_total_mu"],
            "peak_mw": d["max_demand_met_total_mw"],
            "forced_gw": (o["forced_major_mw"] + o["forced_minor_mw"]) / 1000,
            "hydro_pct": h["energy_now_mu"] / h["energy_frl_mu"] * 100,
            "cdd": wx["cdd"],
            "coal_pct_normative": c["stock_pct_normative"],
        },
        index=d.index,
    )
    df["peak_rel_pct"] = df.peak_mw / df.peak_mw.shift(1).rolling(365, min_periods=200).max() * 100
    return df


def ols(y: np.ndarray, X: np.ndarray) -> np.ndarray:
    A = np.column_stack([np.ones(len(X)), X])
    return np.linalg.lstsq(A, y, rcond=None)[0][1:]


def standardise(X: pd.DataFrame) -> pd.DataFrame:
    return (X - X.mean()) / X.std()


def report(name: str, coefs: np.ndarray, boot: np.ndarray, drivers: list):
    lo, hi = np.nanpercentile(boot, [5, 95], axis=0)
    print(f"\n{name}: change in log(1 + shortage MU/day) per 1 SD of each driver, 90% bootstrap interval")
    for i, k in enumerate(drivers):
        clear = "  clear" if lo[i] > 0 or hi[i] < 0 else ""
        print(f"  {k:<22} {coefs[i]:+.3f}  [{lo[i]:+.3f}, {hi[i]:+.3f}]{clear}")


def monthly(df: pd.DataFrame):
    cm = pd.read_csv(REPO / "Dataset/cea_coal_monthly.csv")
    cm.index = pd.PeriodIndex(cm["month"], freq="M")
    m = df.resample("ME").mean()
    m.index = m.index.to_period("M")
    m = m.join(cm[["days_of_stock"]]).dropna(subset=["days_of_stock", "shortage_mu"])
    drivers = ["days_of_stock", "forced_gw", "hydro_pct", "cdd", "peak_rel_pct"]
    m = m.dropna(subset=drivers)
    y = np.log1p(m["shortage_mu"].values)
    X = standardise(m[drivers]).values
    coefs = ols(y, X)
    block, n = 6, len(m)
    boot = []
    for _ in range(N_BOOT):
        starts = rng.integers(0, n - block + 1, size=int(np.ceil(n / block)))
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        boot.append(ols(y[idx], X[idx]))
    print(f"Part 1, monthly: {n} months, {m.index.min()} to {m.index.max()}")
    print(
        f"  Spearman with shortage: "
        + ", ".join(f"{k} {m[k].corr(m['shortage_mu'], method='spearman'):+.2f}" for k in drivers)
    )
    report("Monthly fit", coefs, np.array(boot), drivers)
    low = m["days_of_stock"] < 12
    print(
        f"\n  Months under 12 days of coal: {low.sum()}, mean shortage {m.loc[low, 'shortage_mu'].mean():.1f} MU/day"
        f" (median {m.loc[low, 'shortage_mu'].median():.1f})"
    )
    print(
        f"  Months at 12 days or more:    {(~low).sum()}, mean shortage {m.loc[~low, 'shortage_mu'].mean():.1f} MU/day"
        f" (median {m.loc[~low, 'shortage_mu'].median():.1f})"
    )
    print(
        "  Low-coal months: "
        + ", ".join(
            f"{p} ({v:.1f} d, {s:.1f} MU)"
            for p, v, s in zip(m.index[low], m.loc[low, "days_of_stock"], m.loc[low, "shortage_mu"])
        )
    )
    return m


def within_month(df: pd.DataFrame, drivers: list, label: str):
    x = df.dropna(subset=["shortage_mu"] + drivers).copy()
    x["ym"] = x.index.to_period("M")
    x["y"] = np.log1p(x["shortage_mu"])
    cols = ["y"] + drivers
    dm = x[cols] - x.groupby("ym")[cols].transform("mean")
    sd = dm[drivers].std()
    X = (dm[drivers] / sd).values
    y = dm["y"].values
    coefs = ols(y, X)
    months = x["ym"].values
    groups = {k: np.flatnonzero(months == k) for k in np.unique(months)}
    keys = list(groups)
    boot = []
    for _ in range(N_BOOT):
        idx = np.concatenate([groups[keys[i]] for i in rng.integers(0, len(keys), len(keys))])
        boot.append(ols(y[idx], X[idx]))
    print(f"\n{label}: {len(x)} days in {len(keys)} months, {x.index.min().date()} to {x.index.max().date()}")
    report("Within-month fit", coefs, np.array(boot), drivers)


def main():
    df = load_daily()
    monthly(df)
    within_month(df, ["forced_gw", "hydro_pct", "cdd", "peak_rel_pct"], "Part 2, daily within the month")
    within_month(
        df,
        ["coal_pct_normative", "forced_gw", "hydro_pct", "cdd", "peak_rel_pct"],
        "Part 2b, the same with daily coal stock (% of normative)",
    )
    y = df["shortage_mu"].resample("YE").sum()
    print("\nShortage by year (MU): " + ", ".join(f"{i.year} {v:,.0f}" for i, v in y.items() if i.year >= 2019))


if __name__ == "__main__":
    main()
