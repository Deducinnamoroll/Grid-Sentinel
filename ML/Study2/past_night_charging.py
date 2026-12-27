"""
past_night_charging.py -- did storage already charge at night before Grid-India
published it? (added 2026-12-24). Prints only.

Charging is published from June 2026, but it was inside demand before that. Night
charging flattens the night: demand falls less between midnight and 03:45. This
learns the usual fall from temperature, season and weekday on November 2024 to
October 2025 only, then reads any missing fall afterwards as charging. June to
December 2026, where the truth is published, shows how far off it is.

Limits: anything else that lifts night demand looks the same, one training year,
and any night charging inside the training year is taken as normal.

Usage:
    python ML/Study2/past_night_charging.py     # a few seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
TRAIN_END, FROM = "2025-10-31", "2025-11"
VERSIONS = {
    "temperature": ["c", "T", "sun", "mon"],
    "+ yearly cycle": ["c", "T", "sun", "mon", "s1", "c1"],
    "+ half-yearly cycle": ["c", "T", "sun", "mon", "s1", "c1", "s2", "c2"],
}


def night(p):
    """From a day x slot table: mean of 01:30 to 03:45, and of 00:00 to 00:30."""
    return p.loc[:, "01:30":"03:45"].mean(axis=1), p.loc[:, "00:00":"00:30"].mean(axis=1)


def features(ix, temp):
    k = 2 * np.pi * ix.dayofyear / 365.25
    return pd.DataFrame(
        {
            "c": 1.0,
            "T": temp.reindex(ix),
            "sun": ix.dayofweek == 6,
            "mon": ix.dayofweek == 0,
            "s1": np.sin(k),
            "c1": np.cos(k),
            "s2": np.sin(2 * k),
            "c2": np.cos(2 * k),
        },
        index=ix,
    ).astype(float)


def estimate(demand, temp, cols, train_end=TRAIN_END):
    """GW of extra night demand per day, against the fall expected from the training days."""
    low, mid = night(demand)
    fall = (low / mid - 1).rename("fall")
    d = pd.concat([fall, mid.rename("mid"), features(fall.index, temp)], axis=1).dropna()
    tr = d[:train_end]
    beta = np.linalg.lstsq(tr[cols].values, tr["fall"].values, rcond=None)[0]
    return (d["fall"] - d[cols].values @ beta) * d["mid"] / 1000


def main():
    d = pd.read_csv(REPO / "Dataset/study2_scada.csv", parse_dates=["date"])
    d["slot"] = d["time"].str.slice(0, 5)
    table = lambda c: d.pivot_table(index="date", columns="slot", values=c)
    temp = pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"]).groupby("date")["tmean_c"].mean()
    low, mid = night(table("storage_demand_mw"))
    monthly = lambda x: x.groupby(x.index.to_period("M")).mean()[FROM:]
    out = pd.DataFrame({k: monthly(estimate(table("demand_met_mw"), temp, c)) for k, c in VERSIONS.items()})
    out["published"] = monthly((low - mid) / 1000)
    print("Extra night charging, GW (01:30 to 03:45 above 00:00 to 00:30)")
    print(out.round(1).to_string())
    known = out.dropna()
    print(
        "\nTypical monthly miss where it can be checked (GW):",
        {k: round(float(((known[k] - known["published"]) ** 2).mean() ** 0.5), 2) for k in VERSIONS},
    )


if __name__ == "__main__":
    main()
