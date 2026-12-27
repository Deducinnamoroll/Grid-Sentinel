"""The violation model's own inputs (ML/Study2/features.py
add_violation_features, added 2026-12-23) must use only slots up to the one
the prediction is made in, and must not bridge a gap in the data."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("study2_features_t", ROOT / "ML" / "Study2" / "features.py")
f = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(f)


def frame(days=10, seed=0):
    t = pd.date_range("2026-03-01", periods=96 * days, freq="15min")
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"datetime": t, "freq_hz": 50 + rng.normal(0, 0.12, len(t))})


def test_no_look_ahead():
    full = f.add_violation_features(frame())
    cut_at = full["datetime"].iloc[600]
    part = f.add_violation_features(frame()[lambda d: d.datetime <= cut_at])
    cols = [c for c in f.VIOLATION_FEATURE_COLS if c in part.columns]
    a = full[full.datetime <= cut_at][cols].reset_index(drop=True)
    b = part[cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_gap_gives_nan_not_a_neighbour():
    d = frame()
    gap_day = pd.Timestamp("2026-03-05")
    d = d[d.datetime.dt.normalize() != gap_day]
    out = f.add_violation_features(d).set_index("datetime")
    assert out.loc[pd.Timestamp("2026-03-06 10:00"), ["viol_lead_d1"]].isna().all()
    assert out.loc[pd.Timestamp("2026-03-06 10:00"), "viol_lead_d2"] in (0.0, 1.0)


def test_distance_to_band():
    d = pd.DataFrame(
        {"datetime": pd.date_range("2026-03-01", periods=3, freq="15min"), "freq_hz": [50.0, 49.75, 50.25]}
    )
    out = f.add_violation_features(d)
    assert np.allclose(out["dist_band"], [0.2, 0.05, -0.05])
    assert list(out["viol_now"]) == [0.0, 0.0, 1.0]
    assert f.model_spec("violation_lead")[0] == f.VIOLATION_FEATURE_COLS


def ramp_frame(days=10, seed=1):
    t = pd.date_range("2026-03-01", periods=96 * days, freq="15min")
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"datetime": t, "demand_met_mw": 200_000 + np.cumsum(rng.normal(0, 2500, len(t)))})


def with_delta(d):
    d = d.copy()
    d["demand_delta_mw"] = d["demand_met_mw"].diff()
    return d


def test_ramp_inputs_no_look_ahead():
    full = f.add_ramp_features(with_delta(ramp_frame()))
    cut_at = full["datetime"].iloc[700]
    part = f.add_ramp_features(with_delta(ramp_frame()[lambda d: d.datetime <= cut_at]))
    cols = [c for c in f.RAMP_FEATURE_COLS if c in part.columns]
    a = full[full.datetime <= cut_at][cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, part[cols].reset_index(drop=True))
    assert f.model_spec("ramp_lead")[0] == f.RAMP_FEATURE_COLS
