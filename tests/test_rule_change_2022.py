"""ML/Study2/rule_change_2022.py on made-up days with a known step."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import rule_change_2022 as r  # noqa: E402

IX = pd.date_range("2022-01-01", "2023-12-31")


def test_step_and_rank_find_the_break():
    x = pd.Series(np.where(IX >= r.CHANGE, 60.0, 75.0), index=IX)
    j = r.step(x)
    assert np.isclose(j[r.CHANGE], -15) and j.abs().idxmax() == r.CHANGE
    k, of, most, _ = r.rank(j, r.CHANGE)
    assert k == 0 and of > 500 and np.isclose(most, 0)


def test_state_change_is_in_percent_and_skips_small_states():
    energy = pd.DataFrame({"A": 100.0, "B": 50.0, "Tiny": 1.0}, index=IX)
    net = pd.DataFrame({"A": np.where(IX >= r.CHANGE, -2.0, 0.0), "B": 0.5, "Tiny": -1.0}, index=IX)
    x = r.state_change(net, energy, r.CHANGE)
    assert list(x.index) == ["A", "B"] and np.allclose(x, [-2, 0])
