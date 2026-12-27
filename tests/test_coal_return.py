"""ML/Study2/coal_return.py on made-up days."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import coal_return as c  # noqa: E402


def made_up(returning):
    """Weeks move need by a lot, days by less. `returning` GW of units come back per GW of a high week."""
    rng, ix = np.random.default_rng(3), pd.date_range("2026-06-01", "2026-11-29")
    wk = ix.to_period("W-SUN")
    week = pd.Series(rng.normal(0, 7, wk.nunique()), index=wk.unique()).loc[wk].to_numpy()
    day = rng.normal(0, 5, len(ix))
    available = 180 + returning * week
    return pd.DataFrame(
        {
            "need": 200 + week + day,
            "available": available,
            "coal": 0.88 * available + 0.6 * day,
            "out": 40 - returning * week,
        },
        index=ix,
    )


def test_split_adds_up_to_coal():
    x = c.split(made_up(0.7))
    assert np.allclose(x["units back"] + x["used harder"], x["coal"])


def test_response_puts_returning_units_in_the_weekly_part():
    cols = ["coal", "units back", "used harder", "out"]
    yes, no = (c.response(c.split(made_up(k)), cols, n=50) for k in (0.7, 0.0))
    assert yes["between weeks"][0][1] > 0.5 and yes["between weeks"][0][3] < -0.6
    assert abs(yes["within the week"][0][1]) < 0.05 and abs(yes["within the week"][0][2] - 0.6) < 0.05
    assert abs(no["between weeks"][0][1]) < 0.01


def test_coal_after_low_standby_is_told_apart():
    days = pd.date_range("2025-06-02", periods=140)
    week = np.arange(140) // 7
    need = pd.Series(170 + 8 * np.sin(week * 1.7), index=days)
    spare = pd.Series(np.where(week % 4 < 2, 1.0, 9.0), index=days)
    few = np.where((week - 1) % 4 < 2, 0.5, 0.9)
    level = need.groupby(days.to_period("M")).transform("mean")
    x = pd.DataFrame({"need": need, "coal": few * (need - level), "spare": spare})
    low, other, *_ = c.after_low_standby(x, prepare=lambda p: p.assign(need=p["need"] - level), n=20)
    assert abs(low - 0.5) < 0.02 and abs(other - 0.9) < 0.02
