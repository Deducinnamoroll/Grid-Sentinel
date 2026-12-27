"""ML/Study2/past_night_charging.py on made-up nights with a known answer."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import past_night_charging as p  # noqa: E402


def test_recovers_charging_added_after_training():
    ix = pd.date_range("2024-11-01", "2026-03-31")
    temp = pd.Series(25 + 8 * np.sin(2 * np.pi * ix.dayofyear / 365.25), index=ix)
    slots = pd.date_range("2026-01-01", periods=96, freq="15min").strftime("%H:%M")
    demand = pd.DataFrame(150_000.0, index=ix, columns=slots)
    fall = (-0.08 + 0.001 * temp).values[:, None]
    demand.loc[:, "01:30":"03:45"] = 150_000 * (1 + fall)
    demand.loc["2025-12-01":, "01:30":"03:45"] += 2000
    for cols in p.VERSIONS.values():
        e = p.estimate(demand, temp, cols)
        assert abs(e["2025-11"].mean()) < 0.01
        assert abs(e["2026-01"].mean() - 2) < 0.01
