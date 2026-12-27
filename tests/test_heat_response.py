"""ML/Study1/heat_response.py recovers a planted temperature effect."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study1"))
import heat_response as hr  # noqa: E402


def test_slope_and_shock_filter():
    rng = np.random.default_rng(0)
    t = pd.date_range("2024-01-01", periods=300)
    temp, rain = pd.Series(rng.normal(30, 2, 300), t), pd.Series(rng.exponential(2, 300), t)
    weekday = np.where(t.dayofweek == 6, -8000, 0)
    peak = 200_000 + 5000 * temp - 300 * rain + weekday + rng.normal(0, 200, 300)
    peak.iloc[100] *= 0.5  # a shock: its week, and the week after, must be dropped
    c = hr.weekly_changes(peak, temp, rain)
    assert t[100] not in c.index and t[107] not in c.index
    b, lo, hi, p = hr.slope(c)
    assert abs(b - 5000) < 100 and lo < b < hi and p < 0.001
