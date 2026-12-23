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
