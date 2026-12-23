"""
coal_return.py -- why does coal cover less of a high-need week in 2026 than in
2025? (added 2026-12-24). Prints only.

Coal can answer a week of high need in two ways: units that were out come back,
or running units work harder. Coal output is available capacity (installed minus
out, from the Central Electricity Authority) times how hard it is used, so its
response splits exactly into those two parts.

1. The split, for weeks high for their month and days high for their week.
2. Rivals: less water, gas, the coal shortage, plants at their limit.
3. The same response from daily energy, for every half-year since 2019: does coal
   answer less whenever units do not come back?
4. Why units were out, from the reason given for each one (outage_reasons_daily.csv,
   made by fetch_outage_reasons.py): which kind stopped coming back?

Limits: the capacity out covers coal, lignite and nuclear together, and the
reports do not say which units could have run. The split is arithmetic and does
not by itself show what caused what. Reasons are as reported by the plants.

Usage:
    python ML/Study2/coal_return.py     # about 15 seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import who_covers as wc

REPO = Path(__file__).resolve().parents[2]
REASONS = REPO / "ML/Study2/outage_reasons_daily.csv"
OUT = ["planned_mw", "forced_major_mw", "forced_minor_mw", "other_mw"]


def read(name):
    return pd.read_csv(REPO / f"Dataset/{name}.csv", parse_dates=["date"])


def capacity():
    """GW per day: installed coal capacity, capacity out, and the rest. Gaps of a few days carry the last value."""
    o = read("cea_outages_daily")
    o = o[o["region"] == "All"].drop_duplicates("date").set_index("date")[OUT].sum(axis=1, min_count=1) / 1000
    c = read("cea_coal_daily").drop_duplicates("date").set_index("date")["capacity_mw"] / 1000
    x = pd.DataFrame({"installed": c, "out": o}).sort_index().ffill(limit=5)
    x["available"] = x["installed"] - x["out"]
    return x


def split(x):
    """Coal as the part that follows available capacity (at the month's usual use) and the part from using it harder."""
    use = x["coal"] / x["available"]
    units = use.groupby(use.index.to_period("M")).transform("mean") * x["available"]
    return x.assign(**{"units back": units, "used harder": x["coal"] - units})


def response(x, cols, prepare=wc.within_month, n=3000, seed=0):
    """GW per extra GW of need, for weeks and for days, with resampled weeks."""
    rng, pick, out = np.random.default_rng(seed), None, {}
    for pace, p in wc.by_pace(prepare(x[[*cols, "need"]].dropna())).items():
        wk = p.index.to_period("W-SUN")
        top = p[cols].mul(p["need"], axis=0).groupby(wk).sum().to_numpy()
        low = (p["need"] ** 2).groupby(wk).sum().to_numpy()
        pick = rng.integers(0, len(low), (n, len(low))) if pick is None else pick
        out[pace] = top.sum(0) / low.sum(), top[pick].sum(1) / low[pick].sum(1)[:, None]
    return out


def compare(x, cols, **kw):
    """`response` for 2025 and 2026 and the change, as text by pace."""
    r = {y: response(x[a:b], cols, seed=int(y), **kw) for y, (a, b) in wc.YEARS.items()}
    text = {}
    for pace in r["2025"]:
        (e0, b0), (e1, b1) = r["2025"][pace], r["2026"][pace]
        lo, hi = np.quantile(b1 - b0, [0.025, 0.975], axis=0)
        text[pace] = "; ".join(f"{c} {e0[i]:+.2f} to {e1[i]:+.2f}, change {e1[i] - e0[i]:+.2f} ({lo[i]:+.2f} to {hi[i]:+.2f})" for i, c in enumerate(cols))
    return text


def energy_days(charging):
    """Average GW per day since 2019 from the daily report."""
    s = read("study1_daily").drop_duplicates("date").set_index("date").sort_index()
    x = pd.DataFrame({"need": s["energy_met_total_mu"] - s["wind_gen_total_mu"] - s["solar_gen_total_mu"], "coal": s["gen_coal_mu"] + s["gen_lignite_mu"].fillna(0)}) / 24
    x["need"] -= charging.reindex(x.index).fillna(0)
    x["out"] = capacity()["out"]
    return x[x["need"].between(60, 280)]


def half_years(x, least=100):
    """Per half-year: coal's response and the fall in capacity out per extra GW in high weeks, and average GW out."""
    rows = {}
    for y in range(2019, 2027):
        for name, a, b in (("Jan-May", f"{y}-01-01", f"{y}-05-31"), ("Jun-Dec", f"{y}-06-01", f"{y}-12-22")):
            q = x[a:b].dropna()
            if len(q) >= least:
                e, b_ = response(q, ["coal", "out"], n=1000)["between weeks"]
                rows[f"{y} {name}"] = {"coal": e[0], "low": np.quantile(b_[:, 0], 0.025), "high": np.quantile(b_[:, 0], 0.975), "back": -e[1], "GW out": q["out"].mean()}
    return pd.DataFrame(rows).T


def main():
    d = read("study2_scada").drop_duplicates(["date", "time"])
    d["need"] = d["net_demand_met_mw"] - d["storage_demand_mw"].fillna(0)
    cap, cols = capacity(), ["coal", "units back", "used harder", "out"]
    days = {w: split(wc.daily(d, lo, hi).join(cap)) for w, (lo, hi) in wc.WINDOWS.items()}
    print("1. COAL'S RESPONSE, SPLIT (GW per extra GW of need, 2025 to 2026, 95% interval of the change)")
    for w, x in days.items():
        for pace, t in compare(x, cols).items():
            print(f"  {w}, {pace}: {t}")
    x = days["evening, 18:00 to 23:00"]
    for name, q, f in (("June to August", x[x.index.month <= 8], wc.within_month), ("without December", x[x.index.month < 12], wc.within_month), ("months' own trend removed", x, wc.detrended)):
        print(f"  evening, {name}, between weeks: {compare(q, cols, prepare=f)['between weeks']}")

    print("\n2. RIVALS, evening averages by year")
    coal, water = read("cea_coal_daily").set_index("date"), read("cea_hydro_daily").groupby("date")[["energy_now_mu", "energy_frl_mu"]].sum()
    for y, (a, b) in wc.YEARS.items():
        q, w = x[a:b], water[a:b]
        use = q["coal"] / q["available"]
        print(f"  {y}: need {q['need'].mean():.0f} GW, installed {q['installed'].mean():.0f}, out {q['out'].mean():.0f}, available {q['available'].mean():.0f}; use of available, middle {use.median():.1%}, busiest tenth from {use.quantile(0.9):.1%}, top {use.max():.1%}; "
              f"reservoirs {(w['energy_now_mu'] / w['energy_frl_mu']).mean():.0%} full; hydro {q['hydro'].mean():.1f} GW; plants short of coal, June to August {coal['critical_plants'][a:f'{y}-08-31'].mean():.0f}, later {coal['critical_plants'][f'{y}-09-01':b].mean():.0f}")

    print("\n3. EVERY HALF-YEAR SINCE 2019, daily energy, weeks high for their month")
    h = half_years(energy_days(d.assign(c=d["storage_demand_mw"] / 1000).groupby("date")["c"].mean()))
    for k, r in h.iterrows():
        print(f"  {k}: coal {r['coal']:.2f} ({r['low']:.2f} to {r['high']:.2f}); capacity coming back {r['back']:+.2f}; {r['GW out']:.0f} GW out on average")
    for a, b in (("back", "coal"), ("GW out", "back"), ("GW out", "coal")):
        r, old = spearmanr(h[a], h[b]), spearmanr(h[a][:-1], h[b][:-1])
        print(f"  rank correlation, {a} with {b}: {r.statistic:+.2f} (p {r.pvalue:.3f}, {len(h)} half-years); without the last one {old.statistic:+.2f} (p {old.pvalue:.3f})")

    print("\n4. WHY UNITS WERE OUT (GW, from the reason given for each unit)")
    r = pd.read_csv(REASONS, parse_dates=["date"]).set_index("date")
    r["short of coal"] = r["saving_coal"] + r["no_coal"]
    kinds = ["spare", "short of coal", "planned", "broken", "long_out"]
    for y, (a, b) in wc.YEARS.items():
        q = r[a:b]
        print(f"  {y}, {len(q)} days: " + "; ".join(f"{k} {q[k].mean():.1f}" for k in kinds) + f"; days with under 3 GW spare {(q['spare'] < 3).mean():.0%}")
        print("    spare by month: " + ", ".join(f"{m} {v:.1f}" for m, v in q["spare"].groupby(q.index.month).mean().items()) + "; short of coal: " + ", ".join(f"{m} {v:.1f}" for m, v in q["short of coal"].groupby(q.index.month).mean().items()))
    x = days["evening, 18:00 to 23:00"][["need", "coal"]].join(r[kinds], how="inner")
    for name, q in (("June to December", x), ("June to August", x[x.index.month <= 8])):
        for pace, t in compare(q, ["coal", *kinds]).items():
            print(f"  change in GW out per extra GW of need, {name}, {pace}: {t}")
    print(f"  the same, months' own trend removed, between weeks: {compare(x, ['spare', 'broken', 'planned'], prepare=wc.detrended)['between weeks']}")
    for (y, m), q in x.groupby([x.index.year, x.index.month]):
        s = response(q, ["coal"], n=2)["between weeks"][0][0]
        swing = wc.by_pace(wc.within_month(q))["between weeks"]["need"].std()
        print(f"  {y}-{m:02d}: need {q['need'].mean():.0f} GW, spare {q['spare'].mean():.1f}, coal's response between weeks {s:+.2f}" + (" (weeks hardly differ, ignore)" if swing < 3 else ""))
    print("  Could government orders explain it? (Mundra ordered to run from April 2026, maintenance put off April to June, factory-owned plants ordered from October)")
    print("    " + "; ".join(f"{y}: broken down apart from Tata's Mundra plant {(r[a:b]['broken'] - r[a:b]['mundra']).clip(lower=0).mean():.1f} GW, Mundra out {r[a:b]['mundra'].mean():.1f}" for y, (a, b) in wc.YEARS.items()))
    z = x.join(r["spare_imported"]).assign(**{"spare, not imported coal": lambda t: t["spare"] - t["spare_imported"]})
    for name, q in (("June to December", z), ("July to September, between the orders", z[z.index.month.isin([7, 8, 9])])):
        print(f"    {name}: {compare(q, ['coal', 'spare', 'spare, not imported coal'])['between weeks']}; average spare " + ", ".join(f"{v:.1f}" for v in q["spare"].groupby(q.index.year).mean()))
    for y, (a, b) in wc.YEARS.items():
        q = x[a:b]
        w = wc.within_month(q)
        t = pd.DataFrame({"spare": q["spare"], "need": w["need"], "coal": w["coal"]}).groupby(q.index.to_period("W-SUN")).mean()
        print(f"  {y}: spare capacity in the third of weeks with the highest need for their month {t[t['need'] >= t['need'].quantile(2 / 3)]['spare'].mean():.1f} GW, in the lowest third {t[t['need'] <= t['need'].quantile(1 / 3)]['spare'].mean():.1f}")


if __name__ == "__main__":
    main()
