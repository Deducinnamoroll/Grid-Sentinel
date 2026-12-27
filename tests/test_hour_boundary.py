"""hour_boundary.py: the jump measure ignores trends and finds a spike on the hour."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
from hour_boundary import grid, on_hour  # noqa: E402

DAYS = pd.date_range("2026-01-01", periods=3)


def test_steady_trend_is_not_a_jump():
    w = pd.DataFrame(50 + np.arange(288).reshape(3, 96) * 1e-4, index=DAYS)
    jump, step_in, _ = on_hour(w)
    assert np.nanmax(np.abs(jump.values)) < 1e-6
    assert np.allclose(step_in.values[1:], 0.1)


def test_spike_on_the_hour_is_measured_in_mhz():
    w = pd.DataFrame(50.0, index=DAYS, columns=range(96))
    w[9 * 4] = 50.04
    jump, step_in, step_out = on_hour(w)
    assert np.allclose(jump[9], 40) and np.allclose(jump[10], 0)
    assert np.allclose(step_in[9], 40) and np.allclose(step_out[9], -40)


def test_missing_days_and_faults_stay_missing():
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01", "2026-01-03", "2026-01-03"]),
            "time": ["00:00", "00:00", "00:15"],
            "freq_hz": [50.0, 50.1, 0.0],
        }
    )
    w = grid(df, "freq_hz", 48.5, 51.5)
    assert w.shape == (3, 96)
    assert w.iloc[1].isna().all() and np.isnan(w.iloc[2, 1]) and w.iloc[2, 0] == 50.1
