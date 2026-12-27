"""shape_audit.py and blend_eval.py: the added inputs only use the past."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ML/Study1"))


def _shape():
    spec = importlib.util.spec_from_file_location("study2_features_shape", ROOT / "ML/Study2/features.py")
    f = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f)
    return f


def test_inputs_do_not_change_when_the_future_does():
    s = _shape()
    t = pd.date_range("2026-01-01", periods=40 * 96, freq="15min")
    fq = 50 + np.random.default_rng(0).normal(0, 0.12, len(t))
    cut = 35 * 96 + 50
    cols = s.SHAPE_COLS + s.HISTORY_COLS
    changed = fq.copy()
    changed[cut + 1 :] = 49.0
    a = s.add_shape_features(pd.DataFrame({"datetime": t, "freq_hz": fq}))
    b = s.add_shape_features(pd.DataFrame({"datetime": t, "freq_hz": changed}))
    assert a.loc[cut, cols].notna().all()
    pd.testing.assert_frame_equal(a.loc[:cut, cols], b.loc[:cut, cols])


def test_carried_forward_adds_the_usual_change():
    s = _shape()
    t = pd.date_range("2026-01-01", periods=40 * 96, freq="15min")
    fq = np.where(t.minute == 0, 50.04, 50.0)
    a = s.add_shape_features(pd.DataFrame({"datetime": t, "freq_hz": fq}))
    row = a[(a.datetime == "2026-02-05 09:45")].iloc[0]
    assert abs(row.carried1 - 50.04) < 1e-9 and abs(row.carried2 - 50.0) < 1e-9


def test_weekday_step_ignores_days_after_the_made_day():
    import blend_eval as be

    d = pd.date_range("2025-01-01", periods=120)
    by = pd.Series(np.where(d.dayofweek == 6, 90.0, 100.0), index=d)
    made = d[[100, 101, 102]]
    target = made + pd.Timedelta(days=2)
    later = by.copy()
    later[later.index > made[0]] = 1.0
    a = be.weekday_step(by, made[:1], target[:1])
    assert np.allclose(a, be.weekday_step(later, made[:1], target[:1]))
    full = be.weekday_step(by, made, target)
    assert np.allclose(full, by[target].values / by[made].values - 1)


def test_blend_ridge_ignores_the_future():
    """The ridge half of the live national forecast, made on one day, is the
    same whether or not later days are in the table it was cut from."""
    import predict as p

    df = pd.read_csv(ROOT / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    day = df["date"].iloc[-10]
    later = df.copy()
    later.loc[later["date"] > day, p.TARGET] *= 2
    a, made, target = p.train_and_predict(df[df["date"] <= day].reset_index(drop=True))
    b, _, _ = p.train_and_predict(later[later["date"] <= day].reset_index(drop=True))
    assert a == b and made == day and target == day + pd.Timedelta(days=2)
    actual = df.set_index("date")[p.TARGET][target]
    assert abs(a / actual - 1) < 0.15


def test_weekday_correction_counts_only_its_own_version():
    from predict import weekday_correction

    d = pd.date_range("2026-01-04", periods=10, freq="7D")
    log = pd.DataFrame(
        {
            "target_date": d,
            "actual_mw": 100.0,
            "model_mw": 104.0,
            "predicted_mw": 104.0,
            "model_version": ["old"] * 6 + ["new"] * 4,
        }
    )
    made, target = pd.Timestamp("2026-03-31"), pd.Timestamp("2026-04-05")
    assert abs(weekday_correction(log, made, target, version="new") - 1.02) < 1e-9
    assert weekday_correction(log.iloc[:9], made, target, version="new") == 1.0
    assert weekday_correction(log.drop(columns="model_version"), made, target, version="new") == 1.0


def test_blend_falls_back_when_an_input_is_missing(capsys):
    """With last week's day missing the ridge has no input for it, so the
    forecast must come from the LightGBM alone, not from a zero."""
    import predict as p

    df = pd.read_csv(ROOT / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    gap = df["date"].iloc[-1] - pd.Timedelta(days=5)  # the target's weekday, a week before it
    whole, _, _ = p.train_and_predict(df)
    assert "LightGBM alone" not in capsys.readouterr().out
    holed, _, _ = p.train_and_predict(df[df["date"] != gap].reset_index(drop=True))
    assert "LightGBM alone" in capsys.readouterr().out
    assert abs(holed / whole - 1) < 0.05
