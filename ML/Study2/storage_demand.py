"""
storage_demand.py -- how much of India's reported peak demand is storage
charging (added 2026-12-23). Prints only.

Grid-India counts pumping and battery charging as part of "demand met" (its
report's own footnote) and has published both charging and discharge every 15
minutes since June 2026. For each day this takes the highest demand met, then
the highest demand met with storage charging taken out, and compares them.
Intervals: 95%, whole weeks drawn with replacement inside each month.

It also asks when storage charges, what else is running then, how much storage
lowers the evening climb, and whether the peak is easier to predict without it.

Discharge is as published and seems to include some river water in the monsoon
(section 5): it exceeds charging in August and September.

Limits: one year has not passed, so season and growth in capacity cannot be
fully told apart (see past_night_charging.py for last winter); charging before June 2026 was inside demand too but not published,
so growth against last year cannot be corrected.

Usage:
    python ML/Study2/storage_demand.py     # a few seconds
"""

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
RNG = np.random.default_rng(0)
SOLAR = range(8, 17)  # clock hours counted as solar hours
NIGHT = (22, 23, 0, 1, 2, 3, 4, 5)


def load():
    d = pd.read_csv(REPO / "Dataset/study2_scada.csv", parse_dates=["date"])
    d["t"] = d["date"] + pd.to_timedelta(d["time"].str.slice(0, 5) + ":00")
    return d.drop_duplicates("t").set_index("t").sort_index().dropna(subset=["storage_demand_mw", "demand_met_mw"])


def daily_peaks(s, min_slots=90):
    """Per day: peak as reported, peak without storage charging, and when each fell."""
    s = s.assign(own=s["demand_met_mw"] - s["storage_demand_mw"])
    g = s.groupby("date")
    d = pd.DataFrame(
        {
            "reported": g["demand_met_mw"].max(),
            "own": g["own"].max(),
            "at": g["demand_met_mw"].idxmax(),
            "own_at": g["own"].idxmax(),
        }
    )[g.size() >= min_slots]
    d["charging_at_peak"] = s.loc[d["at"], "storage_demand_mw"].values
    d["inflated"] = d["reported"] - d["own"]
    d["pct"] = 100 * d["inflated"] / d["own"]
    return d


def ci(x, n=1000):
    """95% interval of the mean, whole weeks drawn with replacement."""
    weeks = [g.values for _, g in x.groupby(pd.Grouper(freq="7D")) if len(g)]
    m = [np.concatenate([weeks[i] for i in RNG.integers(0, len(weeks), len(weeks))]).mean() for _ in range(n)]
    return np.percentile(m, [2.5, 97.5])


def main():
    s = load()
    d = daily_peaks(s)
    print(f"{len(d)} days, {d.index.min().date()} to {d.index.max().date()}")
    official = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).set_index("date")[
        "max_demand_met_total_mw"
    ]
    j = pd.concat([d["reported"], official], axis=1, join="inner").dropna()
    print(f"15-minute peak against the official daily peak: median ratio {(j.iloc[:, 0] / j.iloc[:, 1]).median():.4f}")

    print("\n1. DAILY PEAK, WITH AND WITHOUT STORAGE CHARGING")
    solar = lambda t: pd.DatetimeIndex(t).hour.isin(SOLAR)
    d["solar"], d["own_solar"] = solar(d["at"]), solar(d["own_at"])
    for m, g in d.groupby(d.index.to_period("M")):
        lo, hi = ci(g["inflated"] / 1000)
        print(
            f"  {m} ({len(g)} days): {g.reported.mean() / 1000:.1f} -> {g.own.mean() / 1000:.1f} GW, {g.inflated.mean() / 1000:.2f} GW "
            f"({lo:.2f} to {hi:.2f}), {g.pct.mean():.1f}%; largest {g.inflated.max() / 1000:.1f}; peak in solar hours {g.solar.mean():.0%} -> {g.own_solar.mean():.0%}"
        )
    print(
        f"  the time of the peak moves by over an hour on {((d['at'] - d['own_at']).abs() > pd.Timedelta(hours=1)).mean():.0%} of days"
    )

    print("\n2. WHEN STORAGE CHARGES, AND WITH WHAT")
    h, month = s.index.hour, s.index.to_period("M")
    total = s["storage_demand_mw"].groupby(month).sum()
    night = h.isin(NIGHT)
    for m in total.index:
        k = s[(month == m) & night]
        w = k["storage_demand_mw"]
        coal = (k["thermal_mw"] / k["total_gen_mw"] * w).sum() / w.sum()
        days = s.loc[month == m, "date"].nunique()
        print(
            f"  {m}: {total[m] / 4000 / days:.0f} GWh a day, {w.sum() / total[m]:.0%} between 22:00 and 06:00; coal and lignite made {coal:.0%} of power while it charged then"
        )

    print("  one cycle a day or two?  GWh a day")
    use = (
        pd.DataFrame(
            {
                "charged 00:00 to 05:00": s["storage_demand_mw"].where(h < 5),
                "given back 05:00 to 10:00": s["storage_gen_mw"].where((h >= 5) & (h < 10)),
                "charged 08:00 to 17:00": s["storage_demand_mw"].where((h >= 8) & (h < 17)),
                "given back 17:00 to 24:00": s["storage_gen_mw"].where(h >= 17),
            }
        )
        / 4000
    )
    use = use.groupby(s["date"]).sum()
    print(use.groupby(use.index.to_period("M")).mean().round(1).T.to_string())

    print("\n3. CLIMB FROM THE MIDDAY LOW TO THE EVENING HIGH OF DEMAND MINUS WIND AND SOLAR (GW)")
    base = s["net_demand_met_mw"] - s["storage_demand_mw"]

    def climb(x):
        day = x.index.normalize()
        noon, eve = (x.index.hour >= 11) & (x.index.hour < 15), (x.index.hour >= 17) & (x.index.hour < 22)
        return x[eve].groupby(day[eve]).max() - x[noon].groupby(day[noon]).min()

    a, b = climb(base) / 1000, climb(s["net_demand_met_mw"] - s["storage_gen_mw"]) / 1000
    for m in total.index:
        k = a.index.to_period("M") == m
        lo, hi = ci((a - b)[k])
        print(
            f"  {m}: {a[k].mean():.1f} without storage, {b[k].mean():.1f} with; {1 - b[k].mean() / a[k].mean():.0%} lower ({lo:.1f} to {hi:.1f} GW)"
        )

    print("\n4. IS THE PEAK EASIER TO PREDICT WITHOUT IT?  error of repeating the peak of 2 days and 7 days before")
    c = d.reindex(pd.date_range(d.index.min(), d.index.max()))
    for lag in (2, 7):
        e = pd.DataFrame({k: 100 * (c[k] - c[k].shift(lag)).abs() / c[k] for k in ("reported", "own")}).dropna()
        lo, hi = ci(e["own"] - e["reported"])
        print(
            f"  {lag} days: reported {e.reported.mean():.2f}%, without storage {e.own.mean():.2f}%; difference {lo:+.2f} to {hi:+.2f}"
        )

    print("\n5. MORE POWER OR MORE HOURS, AND DOES THE ENERGY ADD UP?")
    day = pd.DataFrame(
        {
            "top": s.groupby("date")["storage_demand_mw"].max() / 1000,
            "taken": s.groupby("date")["storage_demand_mw"].sum() / 4000,
            "back": s.groupby("date")["storage_gen_mw"].sum() / 4000,
        }
    )
    k = day.groupby(day.index.to_period("M")).mean()
    k["hours at top power"], k["back/taken"] = k["taken"] / k["top"], k["back"] / k["taken"]
    k["% of all demand"] = 100 * total / s["demand_met_mw"].groupby(month).sum()
    print(k.round(2).to_string())
    a, b = k.iloc[0], k.iloc[-1]
    print(
        f"  growth in daily charging {b.taken / a.taken:.2f}x = power {b.top / a.top:.2f}x times hours {b['hours at top power'] / a['hours at top power']:.2f}x; "
        f"power is {np.log(b.top / a.top) / np.log(b.taken / a.taken):.0%} of it"
    )


if __name__ == "__main__":
    main()
