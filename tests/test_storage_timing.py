"""ML/Study2/storage_timing.py on small made-up evenings."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import storage_timing as t  # noqa: E402


def test_fill_levels_the_peak_and_keeps_its_limits():
    need = np.array([10.0, 14, 16, 12])
    x = t.fill(need, energy=1.0, cap=9)              # 4 GW-slots: 14 -> 13, 16 -> 13
    assert np.allclose(x, [0, 1, 3, 0], atol=1e-6)
    x = t.fill(need, energy=1.0, cap=2)
    assert x.max() <= 2 + 1e-9 and x.sum() / 4 <= 1 + 1e-9


def test_plan_uses_only_evenings_up_to_two_days_before():
    days = pd.date_range("2026-11-01", periods=12)
    need = pd.DataFrame(np.tile([10.0, 14, 16, 12], (12, 1)), index=days)
    out = pd.DataFrame(1.0, index=days, columns=need.columns)
    cap = pd.Series(9.0, index=days)
    r = t.cuts(need, out, cap)
    assert np.allclose(r["as run"], 1) and np.allclose(r["best"], 3) and np.allclose(r["last week's plan"], 3)
    need.iloc[10] = [30.0, 0, 0, 0]                  # the day before the last must not change its plan
    assert np.isclose(t.cuts(need, out, cap)["last week's plan"].iloc[-1], 3)
