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
    return pd.DataFrame({"need": 200 + week + day, "available": available, "coal": 0.88 * available + 0.6 * day, "out": 40 - returning * week}, index=ix)


def test_split_adds_up_to_coal():
    x = c.split(made_up(0.7))
    assert np.allclose(x["units back"] + x["used harder"], x["coal"])


def test_response_puts_returning_units_in_the_weekly_part():
    cols = ["coal", "units back", "used harder", "out"]
    yes, no = (c.response(c.split(made_up(k)), cols, n=50) for k in (0.7, 0.0))
    assert yes["between weeks"][0][1] > 0.5 and yes["between weeks"][0][3] < -0.6
    assert abs(yes["within the week"][0][1]) < 0.05 and abs(yes["within the week"][0][2] - 0.6) < 0.05
    assert abs(no["between weeks"][0][1]) < 0.01
