"""
predict_states.py -- Daily peak-demand forecast for every state and UT.
Added 2026-11-12.

Same model, horizon (two days past the latest report) and holiday correction
as predict.py and predict_regional.py, one model per state, retrained on every
run, from study3_states.csv's max_demand_met_mw. States use the dashboard's
names (Pipeline/build_dashboard_data.py's STATE_RENAME; DD, DNH and DNHDDPDCL
are summed as "DNH and DD", as the dashboard does), and only states and UTs
are forecast, not bulk consumers or DVC. Logs to
Dataset/predictions/state_forecast.csv, one row per state per target day,
and fills actual_mw / residual_mw once the target day arrives. A state whose
latest day is missing is skipped for that day.

Weather and ranges (added 2026-12-23): the 22 states with a weather point in
Scrapings/fetch_weather.py get their own weather (the day-ahead forecast for
the target day when forecasting); the rest forecast without. In the backtest
(ML/Study1/backtest.py --areas) weather lowered MAPE in 19 of the 22, median
4.72% to 4.30%; it is used for all 22 rather than only those, since picking
by test result would be choosing on the test set. Each row has an 80% range
from that state's own last 180 scored errors (none until it has 30).

Usage:
    python ML/Study1/predict_states.py                     # latest data day + 2
    python ML/Study1/predict_states.py --date 2026-10-05
    python ML/Study1/predict_states.py --from 2026-09-01   # backfill missing days
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / "Pipeline"))

from predict import (
    AREA_RANGE_MIN_ERRORS,
    HORIZON_DAYS,
    REPO_ROOT,
    WEATHER_ACTUAL_CSV,  # noqa: E402
    fill_ranges,
    train_and_predict,
    weather_for,
    weekday_correction,
)
from build_dashboard_data import STATE_RENAME, _is_state  # noqa: E402
from model_versions import MODEL_VERSIONS, stamp  # noqa: E402

STUDY3_CSV = REPO_ROOT / "Dataset" / "study3_states.csv"
LOG = REPO_ROOT / "Dataset" / "predictions" / "state_forecast.csv"
COLS = [
    "prediction_made_date",
    "target_date",
    "state",
    "predicted_mw",
    "model_mw",
    "actual_mw",
    "residual_mw",
    "lower_mw",
    "upper_mw",
    "model_version",
    "logged_on",
]
TARGET = "max_demand_met_mw"


def load_state_series() -> pd.DataFrame:
    """Wide frame: date plus one column of daily peak demand per state/UT."""
    df = pd.read_csv(STUDY3_CSV, parse_dates=["date"])
    df["state"] = df["state"].replace(STATE_RENAME)
    df = df[df["state"].map(_is_state)]
    wide = df.groupby(["date", "state"])[TARGET].sum(min_count=1).unstack("state")
    return wide.sort_index()


def _load_log():
    if LOG.exists():
        return pd.read_csv(LOG, parse_dates=["prediction_made_date", "target_date"])
    return pd.DataFrame(columns=COLS)


def state_weather(states) -> dict:
    """{dashboard state name: weather_for(its weather point)} for states that
    have one (weather_daily.csv uses NLDC's raw names, e.g. UP)."""
    if not WEATHER_ACTUAL_CSV.exists():
        return {}
    raw = pd.read_csv(WEATHER_ACTUAL_CSV, usecols=["state"])["state"].unique()
    out = {}
    for name in raw:
        dash = STATE_RENAME.get(name, name)
        if dash in states:
            out[dash] = weather_for([name])
    return out


# Weekday bias correction (added 2026-12-23), as for the national forecast:
# ML/Study1/paper_eval.py part 5c, 2024 to 2026, cut the error in all 5
# regions (median 3.37% to 3.17%) and 18 of 22 states (4.30% to 4.22%). It
# made J&K and Ladakh and Telangana significantly worse, so they are left out;
# those two were picked on the test years, so the state gain is slightly
# optimistic. The uncorrected forecast is logged as model_mw.
WEEKDAY_SKIP = {"J&K and Ladakh", "Telangana"}  # states without weather were not tested and are not corrected either


def forecast(wide: pd.DataFrame, state: str, made: pd.Timestamp, weather=None):
    s = wide[state].loc[:made]
    if s.empty or pd.isna(s.iloc[-1]) or s.index[-1] != made:
        return None
    df = pd.DataFrame({"date": s.index, TARGET: s.values})
    f, _, _ = train_and_predict(df, target_col=TARGET, weather=weather)
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("Usage:")[0].strip())
    ap.add_argument("--date")
    ap.add_argument("--from", dest="from_date")
    ap.add_argument("--to", dest="to_date")
    args = ap.parse_args()

    wide = load_state_series()
    days = wide.index
    if args.date:
        made_dates = [pd.Timestamp(args.date)]
    elif args.from_date:
        end = pd.Timestamp(args.to_date) if args.to_date else days[-1]
        made_dates = [d for d in days if pd.Timestamp(args.from_date) <= d <= end]
    else:
        made_dates = [days[-1]]

    log = _load_log()
    have = set(zip(pd.to_datetime(log["target_date"]), log["state"])) if len(log) else set()
    wx = state_weather(set(wide.columns))
    new = []
    for made in made_dates:
        target = made + pd.Timedelta(days=HORIZON_DAYS)
        n = 0
        for state in wide.columns:
            if (target, state) in have:
                continue
            m = forecast(wide, state, made, weather=wx.get(state))
            if m is None:
                continue
            c = 1.0
            if state not in WEEKDAY_SKIP and wx.get(state) is not None and len(log):  # tested only with weather
                c = weekday_correction(log[log["state"] == state], made, target, version=MODEL_VERSIONS["states"])
            new.append(
                {
                    "prediction_made_date": made,
                    "target_date": target,
                    "state": state,
                    "predicted_mw": m / c,
                    "model_mw": m,
                    "actual_mw": np.nan,
                    "residual_mw": np.nan,
                    **stamp("states"),
                }
            )
            n += 1
        print(f"{made.date()} -> {target.date()}: {n} state forecast(s)")

    if new:
        log = pd.concat([log, pd.DataFrame(new)], ignore_index=True)
    # Fill actuals for any target day that has arrived.
    for i in log.index[log["actual_mw"].isna()]:
        t, st = pd.Timestamp(log.at[i, "target_date"]), log.at[i, "state"]
        if t in wide.index and st in wide.columns and pd.notna(wide.at[t, st]):
            log.at[i, "actual_mw"] = wide.at[t, st]
            log.at[i, "residual_mw"] = wide.at[t, st] - log.at[i, "predicted_mw"]
    log = log.sort_values(["target_date", "state"]).reset_index(drop=True)
    log = fill_ranges(log, group="state", default=np.nan, min_errors=AREA_RANGE_MIN_ERRORS)
    for c in ("prediction_made_date", "target_date"):
        log[c] = pd.to_datetime(log[c]).dt.strftime("%Y-%m-%d")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    log.reindex(columns=COLS).to_csv(LOG, index=False)
    print(f"Wrote {len(log)} row(s) -> {LOG} ({log['actual_mw'].notna().sum()} scored)")


if __name__ == "__main__":
    main()
