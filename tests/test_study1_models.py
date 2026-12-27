"""Study 1 model pieces that decide what goes live (added 2026-12-23):
festival windows in the holiday correction, the seasonal 80% range, the
regional weather inputs, and the parsers' blanking of a zero maximum demand.
All on small synthetic data, so they run in a second and need no dataset."""

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ML" / "Study1"))
import weather  # noqa: E402
from features import NATIONAL_WINDOWS, HolidayCorrection  # noqa: E402
from predict import range_halfwidth  # noqa: E402


def flat_series(start="2018-01-01", end="2026-12-31", level=200_000.0):
    idx = pd.date_range(start, end)
    return pd.Series(level, index=idx)


# --- holiday correction ------------------------------------------------------


def test_no_windows_by_default():
    corr = HolidayCorrection(flat_series())
    holi = next(d for d, n in corr.hol.items() if "Holi" in n and d.year == 2025)
    assert corr.key(holi) == "Holi"
    assert corr.key(holi + pd.Timedelta(days=1)) is None


def test_windows_key_the_days_around_a_festival():
    corr = HolidayCorrection(flat_series(), windows=NATIONAL_WINDOWS)
    holi = next(d for d, n in corr.hol.items() if "Holi" in n and d.year == 2025)
    assert corr.key(holi) == "Holi"
    assert corr.key(holi - pd.Timedelta(days=1)) == "Holi-1"
    assert corr.key(holi + pd.Timedelta(days=2)) == "Holi+2"
    assert corr.key(holi + pd.Timedelta(days=3)) is None


def test_window_learns_the_dip_after_holi():
    """Demand 8% low on the day after Holi every year: the window's factor for
    that day should be about 0.92, and the plain correction should not see it."""
    s = flat_series()
    plain = HolidayCorrection(s)
    for d, n in plain.hol.items():
        if "Holi" in n and d in s.index:
            s[d + pd.Timedelta(days=1)] *= 0.92
    target = next(d for d, n in plain.hol.items() if "Holi" in n and d.year == 2026) + pd.Timedelta(days=1)
    made = target - pd.Timedelta(days=2)
    assert HolidayCorrection(s).factor(made, target) == 1.0
    assert HolidayCorrection(s, windows=NATIONAL_WINDOWS).factor(made, target) == pytest.approx(0.92, abs=0.005)


def test_diwali_window_wins_over_other_windows():
    corr = HolidayCorrection(flat_series(), windows=NATIONAL_WINDOWS)
    diwali = corr.diwalis[-2]
    assert corr.key(diwali + pd.Timedelta(days=1)) == "diwali+1"


# --- seasonal range ----------------------------------------------------------


def error_log(start="2024-01-01", end="2025-12-31"):
    d = pd.date_range(start, end)
    rel = np.where(d.month.isin([4, 5, 6]), 0.02, 0.01)
    return pd.DataFrame({"target_date": d, "predicted_mw": 100.0, "residual_mw": rel * 100})


def test_seasonal_range_uses_the_same_season():
    log = error_log()
    made = pd.Timestamp("2026-05-01")
    assert range_halfwidth(log, made) == pytest.approx(0.01)
    assert range_halfwidth(log, made, target_date=pd.Timestamp("2026-05-15")) == pytest.approx(0.02)


def test_seasonal_range_wraps_the_year_end():
    log = error_log()
    k = range_halfwidth(log, pd.Timestamp("2026-01-03"), target_date=pd.Timestamp("2026-01-05"))
    assert k == pytest.approx(0.01)


def test_seasonal_range_falls_back_with_too_few_errors():
    log = error_log("2025-11-01", "2025-12-31")  # 61 errors, none near May
    made = pd.Timestamp("2026-04-20")
    assert range_halfwidth(log, made, target_date=pd.Timestamp("2026-04-22")) == range_halfwidth(log, made)


def test_range_uses_only_errors_known_on_the_made_day():
    log = error_log()
    log.loc[log["target_date"] > "2025-06-30", "residual_mw"] = 50.0  # huge, but later
    assert range_halfwidth(log, pd.Timestamp("2025-06-30")) < 0.05


# --- regional weather --------------------------------------------------------


def test_national_weather_has_each_region(monkeypatch):
    states = [
        ("A", "NR", 40.0, 0.0),
        ("B", "NR", 30.0, 8.0),
        ("C", "SR", 33.0, 2.0),
        ("D", "WR", 38.0, 0.0),
        ("E", "ER", 36.0, 1.0),
        ("F", "NER", 28.0, 12.0),
    ]
    monkeypatch.setattr(
        weather, "state_weights", lambda: pd.Series({"A": 3.0, "B": 1.0, "C": 1.0, "D": 1.0, "E": 1.0, "F": 1.0})
    )
    rows = []
    for d in pd.date_range("2025-05-01", periods=3):
        for st, reg, t, rain in states:
            rows.append(
                dict(
                    date=d,
                    state=st,
                    region=reg,
                    tmax_c=t,
                    tmean_c=t - 8,
                    app_tmax_c=t + 2,
                    rh_mean_pct=50.0,
                    precip_mm=rain,
                    sw_rad_mj=20.0,
                )
            )
    out = weather.national_weather(pd.DataFrame(rows))
    for v in weather.MODEL_VARS:
        assert v in out.columns, v
    assert out["nr_tmax_c"].iloc[0] == pytest.approx((3 * 40 + 30) / 4)
    assert out["sr_precip_mm"].iloc[0] == pytest.approx(2.0)
    assert out["ner_precip_mm"].iloc[0] == pytest.approx(12.0)
    assert len(out) == 3


def test_model_features_extend_the_national_ones():
    assert set(weather.WEATHER_FEATURES) <= set(weather.MODEL_FEATURES)
    assert "wx_nr_tmax_c_chg" in weather.MODEL_FEATURES
    assert "wx_nr_precip_mm_chg" not in weather.MODEL_FEATURES
    assert "wx_nr_tmax_c_t" not in weather.WEATHER_FEATURES


# --- zero maximum demand -----------------------------------------------------


@pytest.mark.parametrize("module", ["parse_psp_pdf_xls_file1", "parse_psp_pdf_xls_file2", "parse_psp_xls_pdf_file3"])
def test_zero_peak_with_energy_is_blanked(module):
    mod = importlib.import_module(module)
    row = {
        "date": "2020-03-24",
        "energy_met_total_mu": 2975.0,
        **{f"max_demand_met_{r}_mw": 0 for r in ("nr", "wr", "sr", "er", "ner", "total")},
    }
    out = mod._reconcile_daily(dict(row))
    assert all(out[f"max_demand_met_{r}_mw"] is None for r in ("nr", "wr", "sr", "er", "ner", "total"))
    real = dict(row, max_demand_met_total_mw=145495.0)
    assert mod._reconcile_daily(dict(real))["max_demand_met_total_mw"] == 145495.0


# --- weekday bias ------------------------------------------------------------


def test_weekday_correction_uses_the_uncorrected_forecast():
    from predict import weekday_correction

    d = pd.date_range("2026-01-04", periods=10, freq="7D")  # Sundays
    log = pd.DataFrame({"target_date": d, "actual_mw": 100.0, "model_mw": 102.0, "predicted_mw": 101.0})
    c = weekday_correction(log, pd.Timestamp("2026-03-31"), pd.Timestamp("2026-04-05"))
    assert c == pytest.approx(1 + 0.5 * 0.02)  # half of the model's +2%, not of the corrected +1%
    assert weekday_correction(log, pd.Timestamp("2026-03-31"), pd.Timestamp("2026-04-07")) == 1.0  # a Tuesday


def test_weekday_correction_needs_known_errors():
    from predict import weekday_correction

    d = pd.date_range("2026-01-04", periods=10, freq="7D")
    log = pd.DataFrame({"target_date": d, "actual_mw": 100.0, "predicted_mw": 104.0})
    assert weekday_correction(log, pd.Timestamp("2026-01-20"), pd.Timestamp("2026-01-25")) == 1.0  # only 3 known
    assert weekday_correction(log, pd.Timestamp("2026-01-26"), pd.Timestamp("2026-02-01")) == pytest.approx(1.02)
