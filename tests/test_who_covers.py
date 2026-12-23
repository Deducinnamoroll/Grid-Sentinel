"""ML/Study2/who_covers.py on made-up days with known shares."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import who_covers as w  # noqa: E402


def test_slopes_recover_known_shares_and_ignore_month_levels():
    ix = pd.date_range("2026-06-01", "2026-08-31")
    extra = np.random.default_rng(0).normal(0, 8, len(ix))
    level = ix.month.values * 10.0                       # a change between months must not count
    m = pd.DataFrame({"coal": 0.7 * extra + level, "hydro": 0.3 * extra, "need": extra + level}, index=ix)
    s = w.slopes(w.within_month(m))
    assert np.isclose(s["coal"], 0.7) and np.isclose(s["hydro"], 0.3)


def test_daily_drops_thin_days_and_adds_storage_to_hydro():
    t = [f"{h}:{q:02d}" for h in range(18, 23) for q in (0, 15, 30, 45)]
    d = pd.DataFrame([(day, x) for day in pd.to_datetime(["2026-06-01", "2026-06-02"]) for x in t], columns=["date", "time"])
    for c in w.SOURCES.values():
        d[c] = 1000.0
    d["need"] = 200000.0
    d = d.iloc[:25]                                      # the second day keeps 5 of 20 readings
    m = w.daily(d, "18:00", "22:45")
    assert len(m) == 1 and m["hydro and storage"].iloc[0] == 2 and m["need"].iloc[0] == 200


def test_pace_change_finds_a_shift_that_exists_only_between_weeks():
    rng, parts = np.random.default_rng(1), []
    for y, slow in (("2025", 0.8), ("2026", 0.5)):
        ix = pd.date_range(*w.YEARS[y])
        wk = ix.to_period("W-SUN")
        week = pd.Series(rng.normal(0, 7, wk.nunique()), index=wk.unique()).loc[wk].to_numpy()
        day = pd.Series(rng.normal(0, 6, len(ix)))
        day = (day - day.groupby(np.asarray(wk.astype(str))).transform("mean")).to_numpy()
        coal = slow * week + 0.75 * day
        parts.append(pd.DataFrame({"need": week + day, "coal": coal, "gas": week + day - coal}, index=ix))
    t = w.pace_change(pd.concat(parts), names=("coal", "gas"), n=300, prepare=lambda m: m)
    assert np.isclose(t["between weeks"].loc["change", "coal"], -0.3)
    assert np.isclose(t["within the week"].loc["change", "coal"], 0)
    assert t["between minus within"].loc["high", "coal"] < 0


def test_after_low_frequency_recovers_a_planted_reply():
    rng, ix = np.random.default_rng(2), pd.date_range("2026-06-01", "2026-07-31 23:45", freq="15min")
    f = rng.normal(0, 0.05, len(ix))
    out = np.r_[0, np.cumsum(-300 * f[:-1] / 0.1)] + rng.normal(0, 1, len(ix))    # +300 MW next quarter hour per 0.1 Hz low
    d = pd.DataFrame({"date": ix.normalize(), "time": ix.strftime("%H:%M"), "freq_hz": 50 + f, "storage_demand_mw": 0.0})
    for c in w.SOURCES.values():
        d[c] = out if c == "thermal_mw" else 0.0
    got = w.after_low_frequency(d, "2026-06-01", "2026-07-31", 1)
    assert abs(got["coal"][0] - 300) < 5 and abs(got["storage"][0]) < 1e-6
