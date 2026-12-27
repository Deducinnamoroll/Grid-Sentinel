"""
rule_change_2022.py -- what happened to India's frequency when deviation charges
stopped depending on it (added 2026-12-24). Prints only.

States and generators pay for drawing or supplying power off schedule. On
5 December 2022 new rules cut the link between that charge and grid frequency.
Orders brought it back in two steps: outside the normal band from 28 December,
and more fully from 8 February 2023. This measures the share
of the day in the normal band (49.90 to 50.05 Hz) and how far states drew below
schedule, against eight years of days.

1. The 28 days after against the 28 days before, ranked against every other date.
2. The same step with season, trend, demand, shortage, renewables, hydro and
   outages held constant, for four periods after the change.
3. Whether the recovery came in steps on the two dates the link returned, or
   gradually, and which pair of dates fits best when none is given.
4. States: change in net drawal against schedule, 8 weeks each side, compared
   with the same weeks a year earlier.
5. The next rule change, 16 September 2024, which made the charge follow
   frequency in fine steps when a link already existed: was there a jump?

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
FINER = pd.Timestamp("2024-09-16")
BACK = pd.Timestamp("2022-12-28"), pd.Timestamp("2023-02-08")
PERIODS = {
    "no link, 5 to 27 Dec 2022": ("2022-12-05", "2022-12-27"),
    "link outside the band only, 28 Dec 2022 to 7 Feb 2023": ("2022-12-28", "2023-02-07"),
    "fuller link, 8 Feb to Jun 2023": ("2023-02-08", "2023-06-30"),
    "a year later, Jul 2023 to Jun 2024": ("2023-07-01", "2024-06-30"),
}


def step(x, days=28, least=20):
    """Mean of the `days` from each date on, minus the mean of the `days` before it."""
    r = x.asfreq("D").rolling(days, min_periods=least).mean()
    return (r.shift(-(days - 1)) - r.shift(1)).dropna()


def rank(j, date, away=35):
    """How many dates at least `away` days from `date` had a step as large, of how many."""
    far = j[abs(j.index - date) >= pd.Timedelta(days=away)]
    return int((far.abs() >= abs(j[date])).sum()), len(far), far.loc[far.abs().idxmax()], far.abs().idxmax()


def table(n, what="freq_pct_499_5005"):
    """Time in the normal band (or another column) and the things that could move it, by day."""
    x = pd.DataFrame(
        {
            "y": n[what],
            "energy": n["energy_met_total_mu"] / 100,
            "shortage": n["energy_shortage_total_mu"],
            "renewables": (n["wind_gen_total_mu"] + n["solar_gen_total_mu"]) / 10,
            "hydro": n["hydro_gen_total_mu"] / 100,
            "outages": n["outage_total_total_mw"] / 1e4,
        }
    )
    k = 2 * np.pi * x.index.dayofyear / 365.25
    for j in (1, 2):
        x[f"s{j}"], x[f"c{j}"] = np.sin(j * k), np.cos(j * k)
    return x


def without_known_causes(n, what="freq_pct_499_5005"):
    """Time in the band (or another column) minus what season, demand, shortage, renewables, hydro and outages predict.
    The prediction is learned without December 2022 to June 2023."""
    x = table(n, what).dropna()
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


def recovery(y, dates=BACK):
    """Fits of a daily series: steps on `dates`, a steady trend, a trend that slows, and steps with that trend."""
    t = np.arange(len(y))
    steps = {f"step {d.date()}": (y.index >= d).astype(float) for d in dates}
    shapes = {
        "steps": steps,
        "steady": {"trend": t},
        "slowing": {"trend": np.log1p(t)},
        "steps and slowing": steps | {"trend": np.log1p(t)},
    }
    return {
        k: sm.OLS(y, sm.add_constant(pd.DataFrame(v, index=y.index))).fit(cov_type="HAC", cov_kwds={"maxlags": 14})
        for k, v in shapes.items()
    }


def pairs(y, gap=10):
    """Every pair of step dates at least `gap` days apart and from the ends, best fit first."""
    v, n = y.to_numpy(), len(y)
    c = np.r_[0, np.cumsum(v)]
    fit = [
        (c[i] ** 2 / i + (c[j] - c[i]) ** 2 / (j - i) + (c[n] - c[j]) ** 2 / (n - j), y.index[i], y.index[j])
        for i in range(gap, n - 2 * gap)
        for j in range(i + gap, n - gap)
    ]
    return [(a, b) for _, a, b in sorted(fit, reverse=True)]


def rises_elsewhere(x, size, days=208, at=(23, 65), least=0.9):
    """Of all windows as long as 5 December to 30 June that do not touch it, how many rise by
    `size` at both of the same two points."""
    x, hits, of = x.asfreq("D"), 0, 0
    for s in x.index[: -days + 1]:
        w = x[s : s + pd.Timedelta(days=days - 1)].to_numpy()
        if abs((s - CHANGE).days) > days and np.isfinite(w).mean() >= least:
            a, b, c = np.nanmean(w[: at[0]]), np.nanmean(w[at[0] : at[1]]), np.nanmean(w[at[1] :])
            hits, of = hits + (b - a >= size and c - b >= size), of + 1
    return hits, of


def state_change(net, energy, date, weeks=8, least=20):
    """Per state above `least` MU a day: change in net drawal, % of its energy, across `date`."""
    w, day = pd.Timedelta(weeks=weeks), pd.Timedelta(days=1)
    a, b = slice(date - w, date - day), slice(date, date + w - day)
    big = energy[a].mean() > least
    share = lambda s: 100 * net.loc[s, big].sum() / energy.loc[s, big].sum()
    return (share(b) - share(a)).dropna()


def main():
    n = (
        pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"])
        .drop_duplicates("date")
        .set_index("date")
        .sort_index()
    )
    s = pd.read_csv(REPO / "Dataset/study3_states.csv", parse_dates=["date"])
    net, energy = (s.pivot_table(index="date", columns="state", values=c) for c in ("od_ud_mu", "energy_met_mu"))

    print("1. 28 DAYS AFTER 5 DECEMBER 2022 MINUS THE 28 BEFORE (points of the day)")
    for c, name in (
        ("freq_pct_499_5005", "in the normal band"),
        ("freq_pct_above_5005", "above it"),
        ("freq_pct_below_499", "below it"),
    ):
        j = step(n[c])
        k, of, most, at = rank(j, CHANGE)
        print(
            f"  {name}: {j[CHANGE]:+.1f}; as large on {k} of {of} other dates; largest elsewhere {most:+.1f} on {at.date()}"
        )

    j = step(n["freq_pct_499_5005"])
    print(
        "  largest falls when no date is given:", ", ".join(f"{d.date()} {v:+.1f}" for d, v in j.nsmallest(4).items())
    )
    clean = without_known_causes(n)
    r = step(clean)
    k, of, most, at = rank(r, CHANGE)
    print(
        f"  with known causes removed: {r[CHANGE]:+.1f}; as large on {k} of {of}; largest elsewhere {most:+.1f} on {at.date()}"
    )

    print("\n2. TIME IN THE NORMAL BAND, OTHER THINGS HELD CONSTANT (points, 95% interval)")
    for a, b in (("2019-01-01", "2026-06-30"), ("2021-06-01", "2024-06-30")):
        r = held_constant(n, a, b)
        print(f"  days from {a} to {b} ({int(r.nobs)}, R2 {r.rsquared:.2f})")
        for name in PERIODS:
            lo, hi = r.conf_int().loc[name]
            print(f"    {name}: {r.params[name]:+.1f} ({lo:+.1f} to {hi:+.1f})")
    print(
        "  plain monthly averages:",
        {
            str(k): round(v, 1)
            for k, v in n["freq_pct_499_5005"]["2022-10":"2023-08"]
            .groupby(n["freq_pct_499_5005"]["2022-10":"2023-08"].index.to_period("M"))
            .mean()
            .items()
        },
    )

    print(
        "\n3. DID THE RECOVERY COME IN STEPS? (5 Dec 2022 to 30 Jun 2023, known causes removed; lower BIC fits better)"
    )
    y = clean[CHANGE:"2023-06-30"].dropna()
    for name, f in recovery(y).items():
        print(
            f"  {name}: BIC {f.bic:.0f}, R2 {f.rsquared:.2f};",
            ", ".join(f"{k} {f.params[k]:+.1f} (p {f.pvalues[k]:.3f})" for k in f.params.index[1:]),
        )
    p = pairs(y)
    print(
        f"  best pair of dates when none is given: {p[0][0].date()} and {p[0][1].date()}; the real pair ranks {p.index(BACK) + 1} of {len(p)}"
    )

    k, of = rises_elsewhere(clean, 6)
    print(f"  two rises of 6 points or more at the same spacing: {k} of {of} other windows of the same length")

    print("  by side: the December order acted mostly above the band, the February one on both sides")
    for c, name in (("freq_pct_above_5005", "above the band"), ("freq_pct_below_499", "below it")):
        f = recovery(without_known_causes(n, c)[CHANGE:"2023-06-30"].dropna())
        raw = [
            n[c][d : d + pd.Timedelta(days=27)].mean()
            - n[c][d - pd.Timedelta(days=28) : d - pd.Timedelta(days=1)].mean()
            for d in BACK
        ]
        print(
            f"    {name}: 28-day change as measured {raw[0]:+.1f}, then {raw[1]:+.1f}; steps with known causes removed",
            ", then ".join(f"{v:+.1f}" for v in f["steps"].params.iloc[1:]),
            "; BIC",
            ", ".join(f"{k} {f[k].bic:.0f}" for k in ("steps", "steady", "slowing")),
        )

    print("\n4. STATES AGAINST THEIR SCHEDULE")
    total = 100 * net.sum(axis=1) / n["energy_met_total_mu"]
    w = pd.Timedelta(weeks=8)
    print(
        f"  all states, % of energy: {total[CHANGE - w : CHANGE - pd.Timedelta(days=1)].mean():+.2f} before, {total[CHANGE : CHANGE + w - pd.Timedelta(days=1)].mean():+.2f} after"
    )
    for d in (CHANGE, CHANGE - pd.DateOffset(years=1)):
        x = state_change(net, energy, d)
        print(
            f"  across {d.date()}: {(x < 0).sum()} of {len(x)} states moved towards drawing less than scheduled; median {x.median():+.2f} points, Wilcoxon p {wilcoxon(x).pvalue:.3f}"
        )
    x = state_change(net, energy, CHANGE).median()
    other = [
        state_change(net, energy, d).median()
        for d in pd.date_range("2019-04-01", "2026-06-01", freq="14D")
        if abs(d - CHANGE) > 10 * w / 8
    ]
    print(f"  a median this low on {sum(v <= x for v in other)} of {len(other)} other dates two weeks apart")
    x = state_change(net, energy, pd.Timestamp("2023-07-10"))
    print(
        f"  across 2023-07-10, when frequency recovered: {(x < 0).sum()} of {len(x)} moved towards drawing less; median {x.median():+.2f}"
    )
    q = pd.DataFrame({"band": n["freq_pct_499_5005"], "net": total}).dropna()["2022-07":"2024-06"].resample("7D").mean()
    print(
        f"  week by week, July 2022 to June 2024: correlation of time in the band with net drawal {q.corr().iloc[0, 1]:+.2f}, of their weekly changes {q.diff().corr().iloc[0, 1]:+.2f}"
    )

    print("\n5. 16 SEPTEMBER 2024: THE CHARGE FOLLOWS FREQUENCY IN FINE STEPS (time in the band, points)")
    for name, y in (("as measured", n["freq_pct_499_5005"]), ("known causes removed", clean)):
        for days in (28, 56):
            j = step(y, days, int(0.7 * days))
            k, of, _, _ = rank(j, FINER, days + 7)
            print(
                f"  {name}, {days} days each side: {j[FINER]:+.1f}; as large on {k} of {of} other dates; a rise must pass {j.quantile(0.975):+.1f} to stand out"
            )


if __name__ == "__main__":
    main()
