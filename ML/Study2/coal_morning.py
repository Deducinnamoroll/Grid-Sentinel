"""
coal_morning.py -- has storage taken over part of coal's winter morning climb?
(added 2026-12-24). Prints only.

Each winter morning the grid must climb from a night low to a peak near 08:00
before the sun helps. "Need" is demand minus wind, solar and storage charging;
its climb is the mean of 07:00 to 08:45 minus the mean of 01:00 to 04:45. Coal's
usual share is learned from the winter mornings before April 2026, before storage
was published, and compared with this winter. The same test on the winter of
2025-26, learned from the one before, shows how large a gap arises by itself.

It also judges three predictions about 2027 that were fixed on 2026-12-24, before
any of that data existed. Do not change PREDICTIONS or their limits.

Limits: "coal" is Grid-India's thermal column, coal and lignite together. This
compares winters; it is not an experiment.

Usage:
    python ML/Study2/coal_morning.py     # a few seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

REPO = Path(__file__).resolve().parents[2]
WINTER = (11, 12, 1, 2, 3)
RNG = np.random.default_rng(0)

PREDICTIONS = """Fixed 2026-12-24:
A. Coal, 1 January to 28 February 2027: average gap against coal's usual share.
   HOLDS if the 95% interval is below zero and the average is -5 GW or lower;
   FAILS if the interval reaches zero; else WEAK.
B. Season or lasting, 1 April to 31 May 2027: charging from 00:00 to 05:00.
   SEASONAL below 5 GWh a day, LASTING at 12.4 (half of December 2026) or more, else MIXED.
C. Growth at the same season, June 2027 against June 2026 (30.3 GWh a day).
   GROWTH if daily charging is at least 1.5 times as large, NO GROWTH below 1.1, else SOME."""


def climbs(d):
    """GW from 01:00-04:45 to 07:00-08:45, per day, for need, coal, hydro and storage."""
    slot = d["time"].str.slice(0, 5)
    k = pd.DataFrame(
        {
            "date": d["date"],
            "coal": d["thermal_mw"],
            "hydro": d["hydro_mw"],
            "need": d["net_demand_met_mw"] - d["storage_demand_mw"].fillna(0),
            "storage": d["storage_gen_mw"].fillna(0) - d["storage_demand_mw"].fillna(0),
        }
    )
    part = lambda a, b: k[(slot >= a) & (slot <= b)].groupby("date").mean() / 1000
    return (part("07:00", "08:45") - part("01:00", "04:45")).dropna()


def gap(c, train, test):
    """Coal's climb in `test` minus what its share of need in `train` implies; also R2 of the fit."""
    t = c[train]
    b, a = np.polyfit(t["need"], t["coal"], 1)
    r2 = np.corrcoef(t["need"], t["coal"])[0, 1] ** 2
    return c.loc[test, "coal"] - (a + b * c.loc[test, "need"]), r2


def ci(x, n=2000):
    """95% interval of the mean, whole weeks drawn with replacement."""
    weeks = [g.values for _, g in x.groupby(pd.Grouper(freq="7D")) if len(g)]
    return np.percentile(
        [np.concatenate([weeks[i] for i in RNG.integers(0, len(weeks), len(weeks))]).mean() for _ in range(n)],
        [2.5, 97.5],
    )


def verdict(name, x, lo=None, hi=None):
    if name == "A":
        return "FAILS" if hi >= 0 else "HOLDS" if x <= -5 else "WEAK"
    if name == "B":
        return "SEASONAL" if x < 5 else "LASTING" if x >= 12.4 else "MIXED"
    return "GROWTH" if x >= 1.5 else "NO GROWTH" if x < 1.1 else "SOME"


def main():
    d = pd.read_csv(REPO / "Dataset/study2_scada.csv", parse_dates=["date"])
    c = climbs(d)
    print("1. FIRST 22 DAYS OF DECEMBER, climb in GW")
    for y in (2024, 2025, 2026):
        k = c[f"{y}-12-01" : f"{y}-12-22"]
        print(
            f"  {y} ({len(k)} days): need {k.need.mean():.1f}, coal {k.coal.mean():.1f} ({k.coal.sum() / k.need.sum():.0%}), hydro {k.hydro.mean():.1f}, storage {k.storage.mean():.1f}"
        )

    ix, win = c.index, c.index.month.isin(WINTER)
    first, second = win & (ix < "2025-06-01"), win & (ix >= "2025-06-01") & (ix < "2026-04-01")
    now = win & (ix >= "2026-11-01")
    print("\n2. COAL AGAINST ITS USUAL SHARE OF THE CLIMB (GW)")
    for name, train, test in (
        ("this winter, learned from the two before", first | second, now),
        ("this winter, learned from 2024-25 only", first, now),
        ("check: last winter, learned from 2024-25", first, second),
    ):
        g, r2 = gap(c, train, test)
        print(f"  {name} (R2 {r2:.2f})")
        for m, x in g.groupby(g.index.to_period("M")):
            lo, hi = ci(x)
            print(f"    {m}: {x.mean():+.1f} ({lo:+.1f} to {hi:+.1f})")

    print("\n3. COAL OVER THE WHOLE DAY, first 22 days of December (GW)")
    d["slot"] = d["time"].str.slice(0, 5)
    for y in (2024, 2025, 2026):
        t = (
            d[d["date"].between(f"{y}-12-01", f"{y}-12-22")].pivot_table(
                index="date", columns="slot", values="thermal_mw"
            )
            / 1000
        )
        print(
            f"  {y}: night {t.loc[:, '01:00':'04:45'].mean(axis=1).mean():.0f}, morning high {t.loc[:, '06:00':'09:45'].max(axis=1).mean():.0f}, "
            f"midday low {t.loc[:, '11:00':'14:45'].min(axis=1).mean():.0f}, highest minus lowest {(t.max(axis=1) - t.min(axis=1)).mean():.0f}"
        )

    print("\n4. STORAGE, OR THE COAL SHORTAGE OF AUTUMN 2026?  daily gap since 15 October")
    coal = (
        pd.read_csv(REPO / "Dataset/cea_coal_daily.csv", parse_dates=["date"]).drop_duplicates("date").set_index("date")
    )
    out = pd.read_csv(REPO / "Dataset/cea_outages_daily.csv", parse_dates=["date"])
    out = out[out["region"] == "All"].drop_duplicates("date").set_index("date").drop(columns="region").sum(axis=1)
    g, _ = gap(c, first | second, ix >= "2026-10-15")
    z = pd.DataFrame({"gap": g, "storage": c["storage"], "critical": coal["critical_plants"]}).dropna()
    for cols in (["storage"], ["critical"], ["storage", "critical"]):
        r = sm.OLS(z["gap"], sm.add_constant(z[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
        lim = r.conf_int()
        print(
            f"  {len(z)} days, R2 {r.rsquared:.2f}: "
            + "; ".join(f"{k} {r.params[k]:+.2f} ({lim.loc[k, 0]:+.2f} to {lim.loc[k, 1]:+.2f})" for k in cols)
        )
    print(
        "  by half month:\n"
        + z.groupby([z.index.to_period("M"), np.where(z.index.day < 16, "1-15", "16-")]).mean().round(1).to_string()
    )
    top = d[d["slot"].between("07:00", "08:45")].groupby("date")["thermal_mw"].max()
    spare = ((coal["capacity_mw"] - out - top) / 1000).dropna()
    print(
        "  coal capacity not in outage minus its morning high, 1 to 22 December (GW):",
        {y: round(float(spare[f"{y}-12-01" : f"{y}-12-22"].mean()), 1) for y in (2024, 2025, 2026)},
    )

    print("\n5. PREDICTIONS\n" + PREDICTIONS)
    charge = d.assign(h=d["slot"].str[:2].astype(int)).dropna(subset=["storage_demand_mw"])
    daily = lambda k: k.groupby("date")["storage_demand_mw"].sum() / 4000
    if ix.max() >= pd.Timestamp("2027-02-28"):
        g, _ = gap(c, first | second, (ix >= "2027-01-01") & (ix <= "2027-02-28"))
        lo, hi = ci(g)
        print(f"  A: {g.mean():+.1f} ({lo:+.1f} to {hi:+.1f}) -> {verdict('A', g.mean(), lo, hi)}")
    if ix.max() >= pd.Timestamp("2027-05-31"):
        x = daily(charge[charge["h"] < 5])["2027-04-01":"2027-05-31"].mean()
        print(f"  B: {x:.1f} GWh a day -> {verdict('B', x)}")
    if ix.max() >= pd.Timestamp("2027-06-30"):
        x = daily(charge)
        x = x["2027-06"].mean() / x["2026-06"].mean()
        print(f"  C: {x:.2f} times -> {verdict('C', x)}")
    print(f"  data so far ends {ix.max().date()}")


if __name__ == "__main__":
    main()
