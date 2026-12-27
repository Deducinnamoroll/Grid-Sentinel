"""Records, latest-day summary and stress calendar (Pipeline/dashboard_insights.py),
on a small made-up daily frame so each rule is checked on its own."""

import pandas as pd

from dashboard_insights import _fmt_mw, build_day_summary, build_records, build_stress_calendar


def frame(peaks, start="2025-01-01", **over):
    n = len(peaks)
    d = pd.DataFrame(
        {
            "date": pd.date_range(start, periods=n, freq="D"),
            "max_demand_met_total_mw": peaks,
            "energy_met_total_mu": [4000.0] * n,
            "solar_gen_total_mu": [500.0] * n,
            "wind_gen_total_mu": [200.0] * n,
            "share_res_pct": [15.0] * n,
            "energy_shortage_total_mu": [0.0] * n,
            "peak_shortage_total_mw": [0.0] * n,
            "freq_pct_below_499": [10.0] * n,
            "freq_pct_above_5005": [15.0] * n,
            "gen_total_mu": [4500.0] * n,
            "gen_coal_mu": [3150.0] * n,
            "gen_res_mu": [720.0] * n,
            "gen_hydro_mu": [270.0] * n,
        }
    )
    for k, v in over.items():
        d[k] = v
    return d


def test_indian_digit_grouping():
    assert _fmt_mw(250747) == "2,50,747"
    assert _fmt_mw(999) == "999"
    assert _fmt_mw(5830.4, 1) == "5,830.4"


def test_record_rank_and_steps():
    rec = {r["id"]: r for r in build_records(frame([100, 120, 110, 130, 125]))}["peak"]
    assert (rec["value"], rec["date"]) == (130, "2025-01-04")
    # Days before 2019 are left out.
    early = {r["id"]: r for r in build_records(frame([999, 100, 120], start="2018-12-31"))}["peak"]
    assert early["value"] == 120 and early["days"] == 2
    assert rec["latest"] == 125 and rec["rank"] == 2 and rec["days"] == 5
    # Broken on days 1, 2 and 4 only.
    assert rec["steps"]["value"] == [100, 120, 130]


def test_summary_all_time_record():
    s = build_day_summary(frame([100, 120, 110, 130]))["sentences"]
    assert s[0].endswith("a new all-time record.")


def test_summary_month_record_beats_highest_since():
    # 400 days: a 200 peak early in the first January, then a lower peak this
    # January that still beats every earlier January day.
    peaks = [150] * 400
    peaks[10] = 200  # 2025-01-11, all-time high
    peaks[100] = 190  # April 2025
    peaks[-1] = 180  # 2026-02-04 is the last day, so make it January instead
    d = frame(peaks, start="2024-12-01")
    last = d["date"].iloc[-1]
    assert last.month == 1
    s = build_day_summary(d)["sentences"][0]
    assert "the highest of any January day on record" in s


def test_summary_highest_since_needs_60_days():
    peaks = [100] * 100
    peaks[5] = 150
    peaks[-1] = 140
    assert "highest since" in build_day_summary(frame(peaks))["sentences"][0]
    peaks[-30] = 145  # beaten 29 days ago: too recent to be worth saying
    assert build_day_summary(frame(peaks))["sentences"][0].endswith("MW.")


def test_summary_shortage_wording():
    d = frame([100, 110])
    assert build_day_summary(d)["sentences"][-1] == "No measurable demand went unserved."
    d.loc[1, ["energy_shortage_total_mu", "peak_shortage_total_mw"]] = [11.8, 1283]
    assert (
        build_day_summary(d)["sentences"][-1] == "11.8 MU of demand went unserved, with a peak shortfall of 1,283 MW."
    )


def test_calendar_demand_is_share_of_its_years_peak():
    peaks = [100.0] * 400  # 2019-01-01 .. 2020-02-04
    peaks[10] = 200.0  # 2019's highest
    peaks[50] = 0.0  # a bad report (0 MW) is a gap, not a calm day
    peaks[380] = 125.0  # 2020's highest so far
    cal = build_stress_calendar(frame(peaks, start="2019-01-01"))
    assert cal["demandPct"][0] == 50.0
    assert cal["demandPct"][10] == 100.0
    assert cal["demandPct"][50] is None
    assert cal["demandPct"][-1] == 80.0
    assert cal["outband"][0] == 25.0


def test_summary_curve_fills_96_slots_from_scada():
    d = frame([100, 110])
    assert build_day_summary(d)["curve"] is None
    day = d["date"].iloc[-1]
    era3 = pd.DataFrame({"date": [day] * 3, "time": ["00:00", "10:15", "23:45"], "demand_met_mw": [90.4, 140.6, 95.0]})
    s = build_day_summary(d, era3)
    assert len(s["curve"]) == 96
    assert s["curve"][0] == 90 and s["curve"][41] == 141 and s["curve"][95] == 95 and s["curve"][1] is None
    assert ", around 10:15" in s["sentences"][0]
