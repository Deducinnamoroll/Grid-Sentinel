"""ML/Study2/storage_demand.py on made-up days."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import storage_demand as sd  # noqa: E402


def day(date, demand, charging):
    t = pd.date_range(date, periods=96, freq="15min")
    return pd.DataFrame({"date": pd.Timestamp(date), "demand_met_mw": demand, "storage_demand_mw": charging}, index=t)


def test_peak_moves_when_charging_made_it():
    demand, charging = np.full(96, 100.0), np.zeros(96)
    demand[48], charging[48] = 130, 20   # noon: 110 without charging
    demand[76] = 120                     # 19:00, no charging
    d = sd.daily_peaks(day("2026-06-01", demand, charging)).iloc[0]
    assert (d.reported, d.own, d.inflated, d.charging_at_peak) == (130, 120, 10, 20)
    assert d["at"].hour == 12 and d["own_at"].hour == 19


def test_no_charging_changes_nothing_and_short_days_are_dropped():
    s = pd.concat([day("2026-06-01", np.arange(96.0), np.zeros(96)), day("2026-06-02", np.arange(96.0), np.zeros(96)).head(50)])
    d = sd.daily_peaks(s)
    assert len(d) == 1 and d["inflated"].iloc[0] == 0
