"""
who_covers.py -- when India's grid needs 1 GW more than usual, which plants
supply it? (added 2026-12-24). Prints only.

Need is demand minus wind, solar and storage charging. For each part of the day,
a source's average output is set against that day's need, both measured from
their own month's average. The slope is the GW the source adds for each extra GW
of need; the slopes of all sources add up to about 1. That is compared with the
source's plain share of supply. Intervals resample whole weeks.

Need is then split in two: weeks that run high or low for their month, and days
that run high or low for their week. A last part looks at frequency: what each
source does in the 15 to 60 minutes after a low reading.

Limits: demand met is what was supplied, so on short evenings the need itself is
cut. Storage output was not published before 2026 and probably sat inside hydro,
so years are compared with hydro and storage together.

Usage:
    python ML/Study2/who_covers.py     # about 30 seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
SOURCES = {
    "coal": "thermal_mw",
    "hydro": "hydro_mw",
    "storage": "storage_gen_mw",
    "gas": "gas_mw",
    "nuclear": "nuclear_mw",
    "other": "others_mw",
    "imports": "net_trans_exchange_mw",
}
WINDOWS = {
    "evening, 18:00 to 23:00": ("18:00", "22:45"),
    "morning, 07:00 to 09:00": ("07:00", "08:45"),
    "night, 01:00 to 05:00": ("01:00", "04:45"),
}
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
    return pd.DataFrame(
        [slopes(pd.concat([weeks[i] for i in rng.integers(0, len(weeks), len(weeks))])) for _ in range(n)]
    )


def by_pace(z):
    """Split days (already measured from their month) into the week's average and the day's distance from it."""
    slow = z.groupby(z.index.to_period("W-SUN")).transform("mean")
    return {"between weeks": slow, "within the week": z - slow}


def pace_change(m, names=("coal", "hydro and storage", "gas"), n=4000, seed=0, prepare=within_month):
    """Slopes for each pace and year, their change, and 95% intervals from resampled weeks."""
    rng, est, draws = np.random.default_rng(seed), {}, {}
    for y, (a, c) in YEARS.items():
        pick = None
        for pace, p in by_pace(prepare(m[a:c])).items():
            wk = p.index.to_period("W-SUN")
            top = p[list(names)].mul(p["need"], axis=0).groupby(wk).sum().to_numpy()
            low = (p["need"] ** 2).groupby(wk).sum().to_numpy()
            pick = rng.integers(0, len(low), (n, len(low))) if pick is None else pick
            est[y, pace], draws[y, pace] = top.sum(0) / low.sum(), top[pick].sum(1) / low[pick].sum(1)[:, None]
    rows = {}
    for pace in ("between weeks", "within the week"):
        e, b = est["2026", pace] - est["2025", pace], draws["2026", pace] - draws["2025", pace]
        rows[pace] = est["2025", pace], est["2026", pace], e, *np.quantile(b, [0.025, 0.975], axis=0), b
    e, b = (rows["between weeks"][i] - rows["within the week"][i] for i in (2, 5))
    rows["between minus within"] = None, None, e, *np.quantile(b, [0.025, 0.975], axis=0), b
    return {
        k: pd.DataFrame(
            v[2:5] if v[0] is None else v[:5],
            columns=list(names),
            index=(["2025", "2026"] if v[0] is not None else []) + ["change", "low", "high"],
        )
        for k, v in rows.items()
    }


def detrended(m):
    """Days measured from a straight line through their month, instead of its average."""

    def line(g):
        t = np.arange(len(g)) - (len(g) - 1) / 2
        return g - g.mean() - np.outer(t, t @ (g - g.mean()).to_numpy() / max(t @ t, 1))

    return pd.concat([line(g) for _, g in m.groupby(m.index.to_period("M"))])


def after_low_frequency(d, a, c, steps):
    """MW each source adds in the next `steps` quarter hours per 0.1 Hz of low frequency now. Months' usual
    values at that time of day are removed and the last 15-minute change is held constant. 95% intervals by day."""
    q = d.set_index(d["date"] + pd.to_timedelta(d["time"].str[:5] + ":00")).sort_index().asfreq("15min")
    key = [q.index.to_period("M"), q.index.hour * 4 + q.index.minute // 15]
    own = lambda x: x - x.groupby(key).transform("mean")
    f = own(q["freq_hz"].where(q["freq_hz"].between(49.3, 50.7)))
    out = {}
    for name, col in {
        **{k: SOURCES[k] for k in ("coal", "hydro", "storage", "gas")},
        "charging": "storage_demand_mw",
    }.items():
        x = pd.DataFrame({"y": own(q[col].shift(-steps) - q[col]), "f": f, "before": own(q[col].diff())})[a:c].dropna()
        if len(x) < 1000:
            continue
        A = x[["f", "before"]].to_numpy()
        b = np.linalg.lstsq(A, x["y"], rcond=None)[0]
        score = pd.DataFrame(A * (x["y"].to_numpy() - A @ b)[:, None]).groupby(x.index.normalize()).sum().to_numpy()
        inv = np.linalg.pinv(A.T @ A)
        out[name] = -0.1 * b[0], 0.196 * np.sqrt((inv @ score.T @ score @ inv)[0, 0])
    return out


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
            print(
                f"  {y}, {len(z)} days, need varies by {z['need'].std():.1f} GW: "
                + "; ".join(
                    f"{k} {s[k]:.2f} ({lim.loc[0.025, k]:.2f} to {lim.loc[0.975, k]:.2f}), share {share[k]:.0%}"
                    for k in names[:5]
                )
            )
        diff = (b["2026"].sample(frac=1, random_state=1).reset_index(drop=True) - b["2025"]).quantile([0.025, 0.975])
        s = {y: slopes(within_month(m[a:c])) for y, (a, c) in YEARS.items()}
        print(
            "  change, 2026 minus 2025: "
            + "; ".join(
                f"{k} {s['2026'][k] - s['2025'][k]:+.2f} ({diff.loc[0.025, k]:+.2f} to {diff.loc[0.975, k]:+.2f})"
                for k in ("coal", "hydro and storage", "gas")
            )
        )

    print("\nCHECKS, evening")
    m = daily(d, *WINDOWS["evening, 18:00 to 23:00"])
    week = lambda x: x[x.index.dayofweek < 5]
    for name, f in {
        "June to August": lambda x: x[x.index.month <= 8],
        "September to November": lambda x: x[x.index.month.isin([9, 10, 11])],
        "December": lambda x: x[x.index.month == 12],
        "Mondays to Fridays": week,
    }.items():
        out = []
        for y, (a, c) in YEARS.items():
            z = within_month(f(m[a:c]))
            s = slopes(z)
            lim = boot(z, 400).quantile([0.025, 0.975])
            out.append(
                f"{y} coal {s['coal']:.2f} ({lim.loc[0.025, 'coal']:.2f} to {lim.loc[0.975, 'coal']:.2f}), hydro and storage {s['hydro and storage']:.2f}, gas {s['gas']:.2f}, storage {s['storage']:.2f}"
            )
        print(f"  {name}: " + " | ".join(out))

    print(
        "\nBY PACE: GW per extra GW of need, 2025 to 2026, for weeks high for their month and days high for their week"
    )
    line = lambda t: "; ".join(
        f"{k} "
        + (f"{t.loc['2025', k]:.2f} to {t.loc['2026', k]:.2f}, " if "2025" in t.index else "")
        + f"change {t.loc['change', k]:+.2f} ({t.loc['low', k]:+.2f} to {t.loc['high', k]:+.2f})"
        for k in t
    )
    for w, (lo, hi) in WINDOWS.items():
        for pace, t in pace_change(daily(d, lo, hi)).items():
            print(f"  {w}, {pace}: {line(t)}")
    for name, x, f in (
        ("months' own trend removed", m, detrended),
        ("June to August", m[m.index.month <= 8], within_month),
        ("without December", m[m.index.month < 12], within_month),
    ):
        for pace, t in pace_change(x, prepare=f).items():
            print(f"  evening, {name}, {pace}: {line(t)}")

    print("\nAFTER LOW FREQUENCY: MW added per 0.1 Hz low")
    for y, (a, c) in YEARS.items():
        for steps in (1, 2, 4):
            print(
                f"  {y}, next {15 * steps} minutes: "
                + "; ".join(
                    f"{k} {v:+.0f} ({v - e:+.0f} to {v + e:+.0f})"
                    for k, (v, e) in after_low_frequency(d, a, c, steps).items()
                )
            )


if __name__ == "__main__":
    main()
