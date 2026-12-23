"""
who_covers.py -- when India's grid needs 1 GW more than usual, which plants
supply it? (added 2026-12-24). Prints only.

Need is demand minus wind, solar and storage charging. For each part of the day,
a source's average output is set against that day's need, both measured from
their own month's average. The slope is the GW the source adds for each extra GW
of need; the slopes of all sources add up to about 1. That is compared with the
source's plain share of supply. Intervals resample whole weeks.

Limits: demand met is what was supplied, so on short evenings the need itself is
cut. Storage output was not published before 2026 and probably sat inside hydro,
so years are compared with hydro and storage together.

Usage:
    python ML/Study2/who_covers.py     # about 20 seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
SOURCES = {"coal": "thermal_mw", "hydro": "hydro_mw", "storage": "storage_gen_mw", "gas": "gas_mw", "nuclear": "nuclear_mw",
           "other": "others_mw", "imports": "net_trans_exchange_mw"}
WINDOWS = {"evening, 18:00 to 23:00": ("18:00", "22:45"), "morning, 07:00 to 09:00": ("07:00", "08:45"), "night, 01:00 to 05:00": ("01:00", "04:45")}
YEARS = {"2025": ("2025-06-01", "2025-12-22"), "2026": ("2026-06-01", "2026-12-22")}


def daily(d, lo, hi):
    """Daily means in GW between two times: need and every source. Days with fewer than 80% of readings are dropped."""
    q = d[d["time"].str[:5].between(lo, hi)]
    g = q.groupby("date")
    m = g[list(SOURCES.values())].mean().rename(columns={v: k for k, v in SOURCES.items()}) / 1000
    m["storage"] = m["storage"].fillna(0)
    m["need"] = g["need"].mean() / 1000
    m = m[(g.size() >= 0.8 * g.size().max()) & m["need"].between(50, 280)].dropna()
    m["hydro and storage"] = m["hydro"] + m["storage"]
    return m


def within_month(m):
    return m - m.groupby(m.index.to_period("M")).transform("mean")


def slopes(z):
    return z.drop(columns="need").mul(z["need"], axis=0).sum() / (z["need"] ** 2).sum()


def boot(z, n=1000, seed=0):
    rng = np.random.default_rng(seed)
    weeks = [g for _, g in z.groupby(pd.Grouper(freq="7D")) if len(g)]
    return pd.DataFrame([slopes(pd.concat([weeks[i] for i in rng.integers(0, len(weeks), len(weeks))])) for _ in range(n)])


def main():
    d = pd.read_csv(REPO / "Dataset/study2_scada.csv", parse_dates=["date"]).drop_duplicates(["date", "time"])
    d["need"] = d["net_demand_met_mw"] - d["storage_demand_mw"].fillna(0)
    names = ["coal", "hydro", "storage", "hydro and storage", "gas", "nuclear", "other", "imports"]
    for w, (lo, hi) in WINDOWS.items():
        m = daily(d, lo, hi)
        print(f"\n{w.upper()}  GW from each source per extra GW of need (95% interval), and its share of supply")
        b = {}
        for y, (a, c) in YEARS.items():
            z = within_month(m[a:c])
            s, b[y] = slopes(z), boot(z)
            lim = b[y].quantile([0.025, 0.975])
            share = m[a:c].mean() / m[a:c]["need"].mean()
            print(f"  {y}, {len(z)} days, need varies by {z['need'].std():.1f} GW: " + "; ".join(
                f"{k} {s[k]:.2f} ({lim.loc[0.025, k]:.2f} to {lim.loc[0.975, k]:.2f}), share {share[k]:.0%}" for k in names[:5]))
        diff = (b["2026"].sample(frac=1, random_state=1).reset_index(drop=True) - b["2025"]).quantile([0.025, 0.975])
        s = {y: slopes(within_month(m[a:c])) for y, (a, c) in YEARS.items()}
        print("  change, 2026 minus 2025: " + "; ".join(f"{k} {s['2026'][k] - s['2025'][k]:+.2f} ({diff.loc[0.025, k]:+.2f} to {diff.loc[0.975, k]:+.2f})" for k in ("coal", "hydro and storage", "gas")))

    print("\nCHECKS, evening")
    m = daily(d, *WINDOWS["evening, 18:00 to 23:00"])
    week = lambda x: x[x.index.dayofweek < 5]
    for name, f in {"June to August": lambda x: x[x.index.month <= 8], "September to November": lambda x: x[x.index.month.isin([9, 10, 11])],
                    "December": lambda x: x[x.index.month == 12], "Mondays to Fridays": week}.items():
        out = []
        for y, (a, c) in YEARS.items():
            z = within_month(f(m[a:c]))
            s = slopes(z)
            lim = boot(z, 400).quantile([0.025, 0.975])
            out.append(f"{y} coal {s['coal']:.2f} ({lim.loc[0.025, 'coal']:.2f} to {lim.loc[0.975, 'coal']:.2f}), hydro and storage {s['hydro and storage']:.2f}, gas {s['gas']:.2f}, storage {s['storage']:.2f}")
        print(f"  {name}: " + " | ".join(out))


if __name__ == "__main__":
    main()
