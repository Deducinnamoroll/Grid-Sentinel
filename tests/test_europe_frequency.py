"""fetch_europe_frequency.py: what is kept from a day of 1-second readings."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
from fetch_europe_frequency import DAYS, quarter_hours  # noqa: E402


def payload(values, start="2025-06-10T10:00:00Z"):
    t = pd.date_range(start, periods=len(values), freq="s")
    return {"data": [{"timestamp": a.isoformat(), "values": {"frequency": v}} for a, v in zip(t, values)]}


def test_instant_minute_and_blocks():
    v = [50.0] * 900 + [50.1] + [50.2] * 899
    q = quarter_hours(payload(v))
    assert len(q) == 2 and q["instant"].tolist() == [50.0, 50.1]
    assert abs(q["minute"][1] - (50.1 + 59 * 50.2) / 60) < 1e-4
    assert q["block_before"][1] == 50.0 and np.isnan(q["block_before"][0])


def test_gaps_and_faults_are_missing():
    v = [0.0] + [50.0] * 599 + [None] * 300 + [50.0] * 900
    q = quarter_hours(payload(v))
    assert np.isnan(q["instant"][0])          # a fault reading
    assert np.isnan(q["block_after"][0])      # a third of the block is missing
    assert q["block_after"][1] == 50.0


def test_sampled_days_cover_every_weekday_evenly():
    n = pd.Series(DAYS.dayofweek).value_counts()
    assert len(DAYS) == 98 and len(n) == 7 and n.max() - n.min() <= 1
