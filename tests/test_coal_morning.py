"""ML/Study2/coal_morning.py on made-up days with a known answer."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import coal_morning as m  # noqa: E402


def test_climbs_take_charging_out_of_need():
    t = pd.date_range("2026-12-01", periods=96, freq="15min")
    night, morning = (t.hour >= 1) & (t.hour < 5), (t.hour >= 7) & (t.hour < 9)
    d = pd.DataFrame(
        {
            "date": pd.Timestamp("2026-12-01"),
            "time": t.strftime("%H:%M"),
            "hydro_mw": 5000.0,
            "thermal_mw": np.where(morning, 160_000, 140_000),
            "net_demand_met_mw": np.where(morning, 190_000, 156_000),
            "storage_demand_mw": np.where(night, 6000, 0),
            "storage_gen_mw": np.where(morning, 5000, 0),
        }
    )
    c = m.climbs(d).iloc[0]
    assert (c.need, c.coal, c.hydro, c.storage) == (40, 20, 0, 11)


def test_gap_is_what_the_usual_share_does_not_explain():
    need = np.arange(20.0, 60.0)
    c = pd.DataFrame({"need": need, "coal": 0.8 * need - 5}, index=pd.date_range("2026-01-01", periods=40))
    train = c.index < "2026-01-31"
    c.loc[~train, "coal"] -= 10
    g, r2 = m.gap(c, train, ~train)
    assert np.allclose(g, -10) and r2 > 0.999


def test_verdict_limits():
    assert [m.verdict("A", *x) for x in ((-8, -10, -6), (-3, -4, -1), (-3, -7, 1))] == ["HOLDS", "WEAK", "FAILS"]
    assert [m.verdict("B", x) for x in (1, 8, 20)] == ["SEASONAL", "MIXED", "LASTING"]
    assert [m.verdict("C", x) for x in (1.0, 1.2, 2.0)] == ["NO GROWTH", "SOME", "GROWTH"]
