"""
storage_timing.py -- does India's storage follow the grid's need or the clock?
(added 2026-12-24). Prints only.

1. Does more need on an evening bring more discharge? Days are compared with
   their own month. Need is demand minus wind, solar and storage charging.
2. How much did discharge cut the evening's highest need, and how much could the
   same energy have cut it? Three schedules spend each evening's own energy
   (16:00 to 24:00) at no more than the highest power of the last 14 days:
   the best with hindsight, one planned on the mean of the 7 evenings ending two
   days before, and what happened.

Limits: the schedules ignore ramp limits, network limits, contracts and reserves,
so they are an upper bound. Published discharge seems to include some river water
in August to October (see storage_demand.py).

Usage:
    python ML/Study2/storage_timing.py     # a few seconds
"""

import numpy as np
import pandas as pd

from storage_demand import ci, load

EVENING = ("16:00", "23:45")


def fill(need, energy, cap):
    """GW per slot that lowers the highest need most, with `energy` GWh and at most `cap` GW."""
    lo, hi = need.min() - cap - 1, need.max()
    for _ in range(60):
        level = (lo + hi) / 2
        if np.clip(need - level, 0, cap).sum() / 4 > energy:
            lo = level
        else:
            hi = level
    return np.clip(need - hi, 0, cap)


def cuts(need, out, cap):
    """Per day: GW cut from the evening's highest need as run, at best, and by last week's plan."""
    rows = {}
    for i in range(8, len(need)):
        n, g = need.iloc[i].values, out.iloc[i].values
        cut = lambda x: n.max() - (n - x).max()
        energy, c = g.sum() / 4, cap.iloc[i]
        plan = fill(need.iloc[i - 8 : i - 1].values.mean(axis=0), energy, c)
        rows[need.index[i]] = {"as run": cut(g), "last week's plan": cut(plan), "best": cut(fill(n, energy, c))}
    return pd.DataFrame(rows).T


def main():
    s = load()
    s["slot"] = s.index.strftime("%H:%M")
    s["need"] = s["net_demand_met_mw"] - s["storage_demand_mw"]
    table = lambda c: s.pivot_table(index="date", columns="slot", values=c) / 1000
    need, out = table("need"), table("storage_gen_mw")
    ok = need.notna().all(axis=1) & out.notna().all(axis=1)
    need, out = need[ok], out[ok]
    month = need.index.to_period("M")

    print(f"1. NEED OR CLOCK?  {len(need)} evenings, 17:30 to 23:00, each against its month (GW)")
    dev = lambda p: (lambda x: x - x.groupby(month).transform("mean"))(p.loc[:, "17:30":"22:45"].mean(axis=1))
    n, g = dev(need), dev(out)
    top, low = n >= n.quantile(0.8), n <= n.quantile(0.2)
    print(
        f"  the fifth of evenings with most need against the fifth with least: need {n[top].mean() - n[low].mean():+.1f}, discharge {g[top].mean() - g[low].mean():+.2f}"
    )
    step = out.diff(axis=1)["17:15"]["2026-11-15":]
    print(
        f"  added between 17:00 and 17:15 since 15 November: {step.mean():.1f} GW on average, {step.min():.1f} to {step.max():.1f} over {len(step)} days"
    )
    start = (out.loc[:, "16:00":"21:00"] > 2).idxmax(axis=1)
    print("  usual time discharge passes 2 GW:", {str(m): x.mode()[0] for m, x in start.groupby(month)})

    print("\n2. CUT IN THE EVENING'S HIGHEST NEED (GW)")
    a, b = EVENING
    r = cuts(need.loc[:, a:b], out.loc[:, a:b], out.max(axis=1).rolling(14, min_periods=1).max())
    k = r.groupby(r.index.to_period("M")).mean()
    k["share of best"] = k["as run"] / k["best"]
    print(k.round(2).to_string())
    extra = r["last week's plan"] - r["as run"]
    lo, hi = ci(extra)
    print(
        f"  all {len(r)} days: {r['as run'].mean():.2f} as run, {r['best'].mean():.2f} at best ({r['as run'].sum() / r['best'].sum():.0%}); "
        f"last week's plan adds {extra.mean():.2f} ({lo:.2f} to {hi:.2f}) and is better on {(extra > 0).mean():.0%} of days"
    )


if __name__ == "__main__":
    main()
