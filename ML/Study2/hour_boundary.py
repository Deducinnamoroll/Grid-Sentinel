"""
hour_boundary.py -- India's grid frequency jumps on the hour (added 2026-12-23).

Reads Dataset/study2_scada.csv (one reading every 15 minutes) and changes nothing.

1. Size. The jump at a reading is its frequency minus the mean of the readings
   15 minutes before and after, so a steady rise or fall gives zero. Given for
   each of the 24 hour marks, with 95% intervals from resampling whole weeks.
2. Direction. The European studies use the slope at the hour, not the jump
   above, so this part also gives the plain change from :45 to :00 and from
   :00 to :15, and compares hours when demand is rising with hours when it is
   falling. In Europe the direction follows the demand ramp.
3. Consequence. How often a reading is outside 50.05 and 50.2 Hz (high) or
   49.9 and 49.7 Hz (low), by minute of the hour.
4. Use. Next-day error of three frequency forecasts: always 50 Hz, the mean of
   the last 28 days with the quarter-hour shape removed, and with it kept.
5. Low evenings and shortage. Share of days with an evening reading below
   49.7 Hz (16:30 to 20:00) by that day's reported shortage outside solar
   hours. Same day only: an association, not a warning.

Usage:
    python ML/Study2/hour_boundary.py      # about 20 seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
VALID = (48.5, 51.5)  # Hz; readings outside are meter faults
RNG = np.random.default_rng(0)


def grid(df, col, lo, hi):
    """Days as rows (every calendar day), the 96 readings as columns."""
    t = df["time"].str.split(":", expand=True).astype(int)
    d = df.assign(slot=t[0] * 4 + t[1] // 15).drop_duplicates(["date", "slot"])
    w = d.pivot(index="date", columns="slot", values=col).reindex(columns=range(96))
    w = w.reindex(pd.date_range(w.index.min(), w.index.max()))
    return w.where((w > lo) & (w < hi))


def on_hour(w):
    """Jump, step in and step out (mHz) at each hour mark: three day x 24 frames."""
    v = w.values.ravel() * 1000
    before, after = np.r_[np.nan, v[:-1]], np.r_[v[1:], np.nan]
    out = []
    for x in (v - (before + after) / 2, v - before, after - v):
        out.append(pd.DataFrame(x.reshape(w.shape), index=w.index).iloc[:, ::4].set_axis(range(24), axis=1))
    return out


def week_ci(frame, stat, n=1000):
    """95% interval of stat(rows) when whole weeks are drawn with replacement."""
    weeks = [g.values.astype(float) for _, g in frame.groupby(pd.Grouper(freq="7D")) if len(g)]
    s = [stat(np.concatenate([weeks[i] for i in RNG.integers(0, len(weeks), len(weeks))])) for _ in range(n)]
    return np.percentile(s, [2.5, 97.5], axis=0)


def main():
    df = pd.read_csv(REPO / "Dataset/study2_scada.csv", parse_dates=["date"])
    w = grid(df, "freq_hz", *VALID)
    jump, step_in, step_out = on_hour(w)
    col_mean = lambda a: np.nanmean(a, axis=0)

    print(f"{w.notna().any(axis=1).sum()} days with readings, {w.index.min().date()} to {w.index.max().date()}")
    lo, hi = week_ci(jump, col_mean)
    days = jump.mean(axis=1).dropna()
    print(
        f"\n1. SIZE  mean jump {np.nanmean(jump.values):.1f} mHz; above zero on {(days > 0).mean():.1%} of days; "
        f"95% interval above zero at {(lo > 0).sum()} of 24 hours"
    )
    print(pd.DataFrame({"jump": jump.mean(), "low": lo, "high": hi}).round(0).astype(int).T.to_string())
    print("  by quarter:", jump.mean(axis=1).groupby(jump.index.to_period("Q")).mean().round(0).astype(int).to_dict())

    dem = grid(df, "demand_met_mw", 5e4, 4e5).mean()
    slope = np.array([dem[min(4 * h + 4, 95)] - dem[max(4 * h - 4, 0)] for h in range(24)])
    print("\n2. DIRECTION")
    for name, f in (("jump", jump), ("change :45 to :00", step_in), ("change :00 to :15", step_out)):
        a, b = week_ci(f, col_mean)
        m = f.mean().values
        print(
            f"  {name:<18} up at {(a > 0).sum():>2} hours, down at {(b < 0).sum():>2}, unclear {((a <= 0) & (b >= 0)).sum():>2};"
            f" mean {m[slope > 0].mean():+.0f} mHz when demand is rising, {m[slope < 0].mean():+.0f} when falling"
        )

    print("\n3. SHARE OF READINGS OUTSIDE EACH LIMIT (%), by minute of the hour")
    minute = np.arange(96) % 4
    for name, bad in (
        ("above 50.05", w > 50.05),
        ("above 50.2", w > 50.2),
        ("below 49.9", w < 49.9),
        ("below 49.7", w < 49.7),
    ):
        b = bad.astype(float).where(w.notna())
        ratio = lambda a: np.nanmean(a[:, minute == 0]) / np.nanmean(a[:, minute != 0])
        r = [np.nanmean(b.loc[:, minute == k].values) * 100 for k in range(4)]
        n = b.sum().sum()
        a, c = week_ci(b, ratio, 500)
        print(
            f"  {name:<12} :00 {r[0]:5.2f}  :15 {r[1]:5.2f}  :30 {r[2]:5.2f}  :45 {r[3]:5.2f}   on the hour / rest "
            f"{ratio(b.values):.2f} [{a:.2f}, {c:.2f}], {b.loc[:, minute == 0].sum().sum() / n:.0%} of {int(n)}"
        )

    shape = w.shift(1).rolling(28, min_periods=14).mean()
    flat = pd.DataFrame(
        np.repeat(np.stack([shape.loc[:, minute == k].values for k in range(4)]).mean(0), 4, axis=1),
        index=w.index,
        columns=w.columns,
    )
    ok = shape.notna() & flat.notna() & w.notna()
    print("\n4. NEXT-DAY FREQUENCY, root mean squared error (mHz)")
    for name, p in (
        ("always 50 Hz", flat * 0 + 50),
        ("28-day mean, hour level only", flat),
        ("28-day mean, every quarter-hour", shape),
    ):
        print(f"  {name:<33}{1000 * np.sqrt(np.nanmean(((w - p).where(ok) ** 2).values)):.1f}")

    ev = w.loc[:, 66:80]
    low = (ev < 49.7).any(axis=1).where(ev.notna().sum(axis=1) >= 12)
    s = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).set_index("date")
    j = pd.DataFrame(
        {"low": low.astype(float), "short": pd.to_numeric(s["nonsolar_hr_shortage_mw"], errors="coerce")}
    ).dropna()
    cut = [-1, 0, 500, 1500, 3000, 1e6]
    names = ["none", "to 500", "500 to 1,500", "1,500 to 3,000", "over 3,000"]
    print("\n5. SHARE OF EVENINGS WITH A READING BELOW 49.7 Hz, by that day's shortage outside solar hours (MW)")
    calm = ~((j.index.year == 2026) & j.index.month.isin([9, 10]))
    for name, q in (("all days", j), ("without Sep-Oct 2026", j[calm])):
        g = q.groupby(pd.cut(q.short, cut, labels=names), observed=True)["low"].agg(["mean", "size"])
        print(f"  {name}: " + "; ".join(f"{k} {r['mean']:.0%} of {int(r['size'])}" for k, r in g.iterrows()))

    print("\n6. DO DEMAND DIPS ON THE HOUR EXPLAIN IT?  (same measure on demand, GW)")
    dj = on_hour(grid(df, "demand_met_mw", 5e4, 4e5))[0] / 1e6  # on_hour multiplies by 1000; MW to GW
    dj = dj.where(dj.abs() < 25).reindex(jump.index)
    month = jump.index.to_period("M")
    rows = [np.where(month == p)[0] for p in month.unique()]

    def relation(f, d):
        """Correlation over the 24 hourly means; slope over month x hour means, both averages removed."""
        two_way = lambda z: (z.sub(z.mean(axis=1), axis=0) - z.mean() + z.values.mean()).values.ravel()
        a, b = (two_way(x.groupby(level=0).mean()) for x in (f, d))
        k = np.isfinite(a) & np.isfinite(b)
        return np.corrcoef(f.mean(), d.mean())[0, 1], np.polyfit(b[k], a[k], 1)[0]

    jm, dm = jump.set_axis(month), dj.set_axis(month)
    est, boot = relation(jm, dm), []
    for _ in range(300):
        i = np.concatenate([RNG.choice(r, len(r)) for r in rows])
        boot.append(relation(jm.iloc[i], dm.iloc[i]))
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
    level = np.polyfit(dj.mean(), jump.mean(), 1)[1]
    print(f"  across the 24 hours: correlation {est[0]:+.2f} ({lo[0]:+.2f} to {hi[0]:+.2f})")
    print(
        f"  month by month, each hour's and month's average removed: {est[1]:+.1f} mHz per GW ({lo[1]:+.1f} to {hi[1]:+.1f})"
    )
    print(f"  jump expected with no dip in demand: {level:.0f} of {np.nanmean(jump.values):.0f} mHz")


if __name__ == "__main__":
    main()
