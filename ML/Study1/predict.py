"""
predict.py -- Daily inference for Study 1 (next-day national demand forecast).

Horizon (changed 2026-11-08): the forecast targets HORIZON_DAYS = 2 days after
the latest day in study1_daily.csv. NLDC publishes day D's report during D+1
and CI runs at 16:00 IST, so a "latest + 1" forecast came out on the very day
it predicted, two-thirds of the way through it. "Latest + 2" comes out the day
before its target, which is what a next-day forecast is for. See
make_ahead_target() in features.py.

Retrains the LightGBM baseline fresh on every run rather than loading a saved
model artifact. Training takes only a few seconds on this dataset size
(~2,700 rows), which sidesteps an open question the roadmap flagged and left
unresolved (how to version/store a trained model -- Git LFS? a GitHub release
asset? commit directly?) by not needing a stored artifact at all. A daily
retrain also means the model always reflects the latest data, with no risk of
a stale cached model silently drifting out of date.

Holiday correction (added 2026-11-09): the model's forecast is scaled by the
dip the same holiday showed in past years, for both the target day and the
made day. See HolidayCorrection in features.py for the method and backtest.

Weather (added 2026-12-23): the national model also gets the weather of the
made day and of the target day (ML/Study1/weather.py). It is trained on the
weather that happened and, when forecasting, given the one-day-ahead weather
forecast of the target day from Dataset/weather_forecast_d1.csv
(Scrapings/fetch_weather.py runs earlier in the same workflow). If that
forecast is missing, the run falls back to the model without weather and says
so.
Backtest: ML/Study1/backtest.py.

Range (added 2026-12-23): each forecast gets an 80% range, lower_mw and
upper_mw: the forecast plus or minus the 80th percentile of the live log's own
absolute percentage errors over its last 180 resolved forecasts (split
conformal; at least 60 needed, else the backtest's 4.0%). Only errors already
known on the made day are used. In the backtest this covered 82.7% of days.
Rows logged before ranges existed get theirs filled the same way (fill_ranges):
the forecast itself is untouched and only errors known on its made day count,
so the range is the one the live run would have given.

Seasonal range (2026-12-23): the national range uses only past errors whose
target day fell within 45 days of the same time of year as the day forecast,
when at least 60 such errors are known; otherwise the last 180 as above. In
ML/Study1/paper_eval.py part 4 (716 days from 2025) the rolling range covered
72% of April to June days, the seasonal one 84%, at almost the same average
width (5.88% against 5.77%) and overall coverage nearer 80% (80.0% against
78.4%); the interval score difference is not significant. Rerun with the
regional-weather model: 72% against 80% in April to June, the evenest
coverage through the year, at a slightly narrower width (5.84% against 5.91%). The live log starts
in July 2026, so it falls back to the rolling range until it holds about a
year of errors. Regional and state ranges stay rolling (not tested seasonally).

Weekday bias (added 2026-12-23): the model over-forecast Sundays (+1.5% on
average in 2024-2026, every year) and under-forecast Tuesdays (-1.4%), since a
Sunday forecast starts from a Friday and a Tuesday one from a Sunday. The
national forecast is divided by 1 + half the mean signed error of the last 26
forecasts for the same target weekday known on the made day (at least 4).
ML/Study1/paper_eval.py part 8: 1.88% -> 1.80% on the fixed split (DM p 1e-7),
1.84% -> 1.81% on the rolling origin (p 0.006). The error is measured on the
model's own forecast before this correction, logged as model_mw, so
corrections do not stack. Regional and most state forecasts get the same correction (predict_regional.py, predict_states.py).

Blend (added 2026-12-23, national-v2, regional-v2, states-v2): the forecast is
the plain average of the LightGBM and a ridge regression in which today's peak and last
week's count differently for each weekday (weekday_lags in features.py, after
Clements, Hurn and Li 2016), both trained on the same rows and inputs.
ML/Study1/blend_eval.py: 1.82% -> 1.69% on the fixed split (DM p 1e-8), 1.81%
-> 1.69% walk-forward (p 4e-8). The weekday correction then uses only errors of
this version, since the blend's bias is about half the LightGBM's; it starts
once four forecasts for a weekday are scored, about a month in. Without it the
blend scored 1.71%. The same blend beat the LightGBM in all 5 regions and all 33
states (blend_eval.py --areas; significant in 34 of the 38 after Holm), so those
forecasts use it too. If a day the ridge needs is missing, the LightGBM is used alone.

Maintains a persistent forecast/residual log at
Dataset/predictions/study1_forecast.csv:
  - Each run appends a new forecast row for the latest date currently in
    study1_daily.csv + HORIZON_DAYS (tomorrow, as seen on the day CI runs), if not
    already present. prediction_made_date is the latest data day used, not
    the day the run happened (that is one day later).
  - Each run also back-fills actual_mw/residual_mw for any earlier row whose
    target_date has since arrived in study1_daily.csv. This residual signal
    (actual - predicted) is what Phase 4 is designed to consume as an
    anomaly-detection input feature.

Safe to run more than once on the same day: if a forecast for that target
already exists in the log, it's left alone rather than duplicated or
overwritten (matches update_live.py's idempotency convention).

Usage:
    python ML/Study1/predict.py                      # latest data day + 2 (daily CI)
    python ML/Study1/predict.py --date 2026-10-05    # data through 2026-10-05 (forecasts 10-07)
    python ML/Study1/predict.py --from 2026-09-30    # every day from there to the latest
                                                     # whose forecast is missing from the log
                                                     # (--to caps the range)

A backfilled forecast only sees data through its --date day (the frame is cut
there before features and training), so it is what the live run would have output
that day, not a forecast informed by days that had not happened yet.
"""

import argparse
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from features import (
    NATIONAL_WINDOWS,  # noqa: E402
    TARGET,
    HolidayCorrection,
    build_feature_table,
    make_ahead_target,
    weekday_lags,
)
from model_versions import MODEL_VERSIONS, stamp  # noqa: E402
from weather import AREA_VARS, MODEL_VARS, area_weather, feature_names, national_weather, weather_features  # noqa: E402

NATIONAL_TARGET = TARGET  # train_and_predict shadows TARGET locally

STUDY1_CSV = REPO_ROOT / "Dataset" / "study1_daily.csv"
FORECAST_LOG = REPO_ROOT / "Dataset" / "predictions" / "study1_forecast.csv"

# Days between the latest data day and the forecast target. 2 = the day after
# CI publishes the forecast (see the module docstring).
HORIZON_DAYS = 2

FORECAST_COLS = [
    "prediction_made_date",
    "target_date",
    "predicted_mw",
    "model_mw",
    "actual_mw",
    "residual_mw",
    "lower_mw",
    "upper_mw",
    "model_version",
    "logged_on",
]

USE_WEATHER = True
WEATHER_ACTUAL_CSV = REPO_ROOT / "Dataset" / "weather_daily.csv"
WEATHER_FORECAST_CSV = REPO_ROOT / "Dataset" / "weather_forecast_d1.csv"

WEEKDAY_K = 26  # weekday bias: same-weekday forecasts averaged
WEEKDAY_SHRINK = 0.5  # ...and the share of their mean error removed
WEEKDAY_MIN = 4

RIDGE_ALPHA = 1.0  # 1 to 100 all beat the LightGBM (study1_blend_eval_notes.md)

RANGE_LEVEL = 0.80
RANGE_WINDOW = 180
RANGE_MIN_ERRORS = 60
RANGE_DEFAULT = 0.040  # ML/Study1/backtest.py, validation year 2023
SEASON_DAYS = 45  # seasonal range: errors within this many days of the same day of the year
SEASON_MIN_ERRORS = 60  # ...and at least this many of them, else the rolling range
# Regional and state forecasts: no range until an area has 30 scored errors of
# its own (their errors differ too much from area to area for one default).
AREA_RANGE_MIN_ERRORS = 30

_WEATHER = None


def _raw_weather():
    """(observed, day-ahead forecast) per-state weather, read once per run, or
    None if either file is missing."""
    global _WEATHER
    if _WEATHER is None:
        try:
            actual = pd.read_csv(WEATHER_ACTUAL_CSV, parse_dates=["date"])
            fc = pd.read_csv(WEATHER_FORECAST_CSV, parse_dates=["target_date"]).rename(columns={"target_date": "date"})
            _WEATHER = (actual, fc)
        except FileNotFoundError as exc:
            print(f"No weather data ({exc.filename}); forecasting without weather.")
            _WEATHER = False
    return _WEATHER or None


def weather_for(states=None):
    """Weather for one forecast: (observed, day-ahead forecast, variables) for
    the given states (raw names as in weather_daily.csv), or national weather
    if states is None. None if there is no weather data or no state matches."""
    raw = _raw_weather()
    if raw is None:
        return None
    actual, fc = raw
    if states is None:
        return national_weather(actual), national_weather(fc), MODEL_VARS
    a, f = area_weather(actual, states), area_weather(fc, states)
    if a.empty:
        return None
    return a, f, AREA_VARS


def fill_ranges(
    log: pd.DataFrame, group=None, default=RANGE_DEFAULT, min_errors=RANGE_MIN_ERRORS, seasonal=False
) -> pd.DataFrame:
    """Fill lower_mw/upper_mw on rows that have none (rows from before ranges
    were added on 2026-12-23), each from the errors known on its made day.
    `group` (for example "region") keeps each area's errors to itself."""
    for c in ("lower_mw", "upper_mw"):
        if c not in log:
            log[c] = np.nan
    parts = [log] if group is None else [g for _, g in log.groupby(group)]
    for part in parts:
        for i in part.index[part["lower_mw"].isna() & part["predicted_mw"].notna()]:
            target = pd.Timestamp(part.at[i, "target_date"]) if seasonal else None
            k = range_halfwidth(part, pd.Timestamp(part.at[i, "prediction_made_date"]), default, min_errors, target)
            log.at[i, "lower_mw"] = part.at[i, "predicted_mw"] * (1 - k)
            log.at[i, "upper_mw"] = part.at[i, "predicted_mw"] * (1 + k)
    return log


def range_halfwidth(
    log: pd.DataFrame, made_date, default=RANGE_DEFAULT, min_errors=RANGE_MIN_ERRORS, target_date=None
) -> float:
    """80th percentile of the last RANGE_WINDOW resolved absolute percentage
    errors whose actual was known by `made_date`; `default` (NaN for no
    range) when fewer than `min_errors` are known. With `target_date`, the
    seasonal range: only known errors within SEASON_DAYS of its day of the
    year, if there are at least SEASON_MIN_ERRORS of them."""
    if log.empty or "residual_mw" not in log:
        return default
    done = log[log["residual_mw"].notna() & (pd.to_datetime(log["target_date"]) <= made_date)]
    if target_date is not None:
        dd = (pd.to_datetime(done["target_date"]).dt.dayofyear - pd.Timestamp(target_date).dayofyear).abs()
        near = done[np.minimum(dd, 365 - dd) <= SEASON_DAYS]
        if len(near) >= SEASON_MIN_ERRORS:
            return float(np.quantile((near["residual_mw"] / near["predicted_mw"]).abs(), RANGE_LEVEL))
    done = done.sort_values("target_date").tail(RANGE_WINDOW)
    if len(done) < min_errors:
        return default
    return float(np.quantile((done["residual_mw"] / done["predicted_mw"]).abs(), RANGE_LEVEL))


def weekday_correction(log: pd.DataFrame, made_date, target_date, version=None) -> float:
    """Divide the model's forecast by this: 1 + WEEKDAY_SHRINK times the mean
    signed error ((forecast - actual) / actual) of the model's last WEEKDAY_K
    forecasts for the target's weekday whose actual was known by `made_date`.
    Measured on model_mw (the forecast before this correction) where logged,
    else predicted_mw (rows from before 2026-12-23, which had none). 1.0 with
    fewer than WEEKDAY_MIN such forecasts. With `version`, only rows that model
    version made count: another version has a different bias."""
    if version is not None:
        if "model_version" not in log:
            return 1.0
        log = log[log["model_version"] == version]
    if log.empty or "actual_mw" not in log:
        return 1.0
    t = pd.to_datetime(log["target_date"])
    model = log["model_mw"] if "model_mw" in log else pd.Series(np.nan, index=log.index)
    model = model.fillna(log["predicted_mw"])
    ok = (
        (log["actual_mw"] > 0)
        & model.notna()
        & (t <= made_date)
        & (t.dt.dayofweek == pd.Timestamp(target_date).dayofweek)
    )
    done = log[ok].assign(_t=t[ok], _m=model[ok]).sort_values("_t").tail(WEEKDAY_K)
    if len(done) < WEEKDAY_MIN:
        return 1.0
    return float(1 + WEEKDAY_SHRINK * ((done["_m"] - done["actual_mw"]) / done["actual_mw"]).mean())


CALENDAR_COLS = ("dow", "month", "year", "is_weekend", "day_of_year")


def _load_log() -> pd.DataFrame:
    if FORECAST_LOG.exists():
        return pd.read_csv(FORECAST_LOG, parse_dates=["prediction_made_date", "target_date"])
    return pd.DataFrame(columns=FORECAST_COLS)


def _backfill_actuals(log: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """Fill actual_mw/residual_mw for any past forecast whose target_date now has real data."""
    if log.empty:
        return log
    daily_lookup = daily.set_index("date")[TARGET]
    unresolved = log["actual_mw"].isna()
    for idx in log.index[unresolved]:
        tdate = log.at[idx, "target_date"]
        if tdate in daily_lookup.index:
            actual = daily_lookup.loc[tdate]
            log.at[idx, "actual_mw"] = actual
            log.at[idx, "residual_mw"] = actual - log.at[idx, "predicted_mw"]
    return log


def _ridge_delta(train_rows, predict_row, feature_cols, df, col):
    """The ridge half of the blend: predicted change from today's peak. Trained
    on rows with every input present; None if the forecast row is missing one."""
    by = df.set_index("date")[col]

    def inputs(rows):
        last_week = (rows["target_date"] - pd.Timedelta(days=7)).map(by).values
        return weekday_lags(
            rows[feature_cols], rows["date"].dt.dayofweek.values, rows[f"{col}_today"].values, last_week
        )

    def complete(rows):
        last_week = (rows["target_date"] - pd.Timedelta(days=7)).map(by)
        return rows[feature_cols + [f"{col}_today"]].notna().all(axis=1) & last_week.notna()

    if not complete(predict_row).iloc[0]:
        return None
    rows = train_rows[complete(train_rows)]
    X, y = inputs(rows), rows[col] - rows[f"{col}_today"]
    scaler = StandardScaler().fit(X)
    ridge = Ridge(alpha=RIDGE_ALPHA).fit(scaler.transform(X), y)
    return float(ridge.predict(scaler.transform(inputs(predict_row)))[0])


def train_and_predict(df: pd.DataFrame, target_col: str = TARGET, weather="auto"):
    """Returns (forecast_mw, latest_data_date, target_date). `target_col` is the
    national peak by default; predict_regional.py passes a regional peak.
    `weather`: "auto" (national weather for the national target, none
    otherwise), None, or a weather_for() result for a region or state."""
    if isinstance(weather, str):
        weather = weather_for() if target_col == NATIONAL_TARGET else None
    TARGET = target_col  # noqa: N806 -- shadows the module constant on purpose
    feat_df = build_feature_table(df, col=TARGET)
    feat_df = make_ahead_target(feat_df, horizon=HORIZON_DAYS, col=TARGET)
    feat_df["target_date"] = feat_df["date"] + pd.Timedelta(days=HORIZON_DAYS)

    prefixes = (f"{TARGET}_lag", f"{TARGET}_roll")
    feature_cols = [c for c in feat_df.columns if c.startswith(prefixes) or c in CALENDAR_COLS]

    predict_row = feat_df.iloc[[-1]]  # latest row: TARGET is NaN here (its target day is in the future)
    if USE_WEATHER and weather is not None:
        actual_wx, fc_wx, wx_vars = weather
        wx_cols = feature_names(wx_vars)
        # Train on the weather that happened; forecast with the target day's
        # day-ahead weather forecast, the only weather known in advance.
        live = weather_features(predict_row, made_wx=actual_wx, target_wx=fc_wx, vars_=wx_vars)
        if live[wx_cols].notna().all(axis=1).iloc[0]:
            feat_df = weather_features(feat_df, made_wx=actual_wx, target_wx=actual_wx, vars_=wx_vars)
            predict_row = live
            feature_cols = feature_cols + wx_cols
            if target_col == NATIONAL_TARGET:
                print("Using weather (target day: day-ahead forecast)")
        else:
            print("No day-ahead weather forecast for the target day; forecasting without weather.")

    trainable = feat_df.dropna(subset=[f"{TARGET}_lag365"]).reset_index(drop=True)
    train_rows = trainable[trainable[TARGET].notna()]

    if predict_row[f"{TARGET}_lag365"].isna().any():
        raise RuntimeError("Not enough history for the latest row to build lag365 -- cannot predict.")

    # Time-aware holdout for early stopping only -- last 90 days of the trainable range.
    # Not a backtest split (that's what 03_baseline.ipynb is for); this is production
    # training that uses every available day to make the single live prediction.
    cutoff = train_rows["date"].max() - pd.Timedelta(days=90)
    tr = train_rows[train_rows["date"] <= cutoff]
    val = train_rows[train_rows["date"] > cutoff]

    X_train, y_train = tr[feature_cols], tr[TARGET] - tr[f"{TARGET}_today"]
    X_val, y_val = val[feature_cols], val[TARGET] - val[f"{TARGET}_today"]

    model = lgb.LGBMRegressor(n_estimators=500, learning_rate=0.05, random_state=42, verbosity=-1)
    model.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        callbacks=[lgb.early_stopping(30, verbose=False)],
    )

    pred_delta = model.predict(predict_row[feature_cols])[0]
    ridge_delta = _ridge_delta(train_rows, predict_row, feature_cols, df, TARGET)
    if ridge_delta is None:
        print("A recent day is missing; forecasting with the LightGBM alone.")
    else:
        pred_delta = (pred_delta + ridge_delta) / 2
    forecast = pred_delta + predict_row[f"{TARGET}_today"].values[0]

    today = pd.Timestamp(predict_row["date"].values[0])
    target = today + pd.Timedelta(days=HORIZON_DAYS)

    # Holiday correction (added 2026-11-09): see HolidayCorrection in features.py.
    corr = HolidayCorrection(
        df.set_index("date")[TARGET], windows=NATIONAL_WINDOWS if target_col == NATIONAL_TARGET else None
    )
    factor = corr.factor(today, target)
    if factor != 1.0:
        print(
            f"Holiday correction x{factor:.3f} (made day: {corr.key(today) or 'none'}, "
            f"target: {corr.key(target) or 'none'}); model alone said {forecast:,.1f} MW"
        )
    forecast *= factor
    return forecast, today, target


def _select_made_dates(args, df: pd.DataFrame, log: pd.DataFrame) -> list:
    """Days the forecast is 'made on'. Default: the latest day in the data. --date:
    that one day. --from/--to: every data day in the range whose forecast
    (made_date + HORIZON_DAYS) is not in the log yet."""
    days = df["date"]
    latest = days.iloc[-1]
    if args.date:
        day = pd.Timestamp(args.date)
        if day not in set(days):
            print(f"ERROR: {day.date()} is not a day in study1_daily.csv.")
            sys.exit(1)
        return [day]
    if args.from_date:
        start = pd.Timestamp(args.from_date)
        end = pd.Timestamp(args.to_date) if args.to_date else latest
        logged_targets = set(log["target_date"]) if not log.empty else set()
        return [d for d in days if start <= d <= end and d + pd.Timedelta(days=HORIZON_DAYS) not in logged_targets]
    return [latest]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("Usage:")[0].strip())
    parser.add_argument("--date", help="Forecast as if run on this day (YYYY-MM-DD) instead of the latest.")
    parser.add_argument(
        "--from",
        dest="from_date",
        help="Backfill every day from here (YYYY-MM-DD) whose forecast is missing from the log.",
    )
    parser.add_argument("--to", dest="to_date", help="With --from: last day to backfill (default: latest).")
    args = parser.parse_args()

    if not STUDY1_CSV.exists():
        print(f"ERROR: {STUDY1_CSV} not found. Run the daily scrape / build_all.py first.")
        sys.exit(1)

    df = pd.read_csv(STUDY1_CSV, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    log = _load_log()
    made_dates = _select_made_dates(args, df, log)
    if not made_dates:
        print("Nothing to forecast: every requested day is already in the log.")

    log = _backfill_actuals(log, df)
    for made_date in made_dates:
        model_fc, today, target = train_and_predict(df[df["date"] <= made_date].reset_index(drop=True))
        c = weekday_correction(log, today, target, version=MODEL_VERSIONS["national"])
        forecast = model_fc / c
        if c != 1.0:
            print(f"Weekday correction /{c:.4f} ({target.day_name()}); model alone said {model_fc:,.1f} MW")
        k = range_halfwidth(log, today, target_date=target)
        print(f"Prediction made on data through {today.date()}")
        print(f"Forecast for {target.date()}: {forecast:,.1f} MW (80% range +/-{k:.1%})")

        already_predicted = (log["target_date"] == target).any() if not log.empty else False
        if already_predicted:
            print(f"Forecast for {target.date()} already exists in the log -- not duplicating.")
        else:
            new_row = pd.DataFrame(
                [
                    {
                        "prediction_made_date": today,
                        "target_date": target,
                        "predicted_mw": forecast,
                        "model_mw": model_fc,
                        "actual_mw": np.nan,
                        "residual_mw": np.nan,
                        "lower_mw": forecast * (1 - k),
                        "upper_mw": forecast * (1 + k),
                        **stamp("national"),
                    }
                ]
            )
            log = pd.concat([log, new_row], ignore_index=True)

    # A backfilled forecast's target day is usually already in the data, so fill its actual now.
    log = _backfill_actuals(log, df)
    log = log.sort_values("target_date").reset_index(drop=True)
    log = fill_ranges(log, seasonal=True)
    # Rows appended to an empty log are plain Timestamps in an object column,
    # which to_csv writes as "YYYY-MM-DD 00:00:00". Always write bare dates.
    for c in ("prediction_made_date", "target_date"):
        log[c] = pd.to_datetime(log[c]).dt.strftime("%Y-%m-%d")
    FORECAST_LOG.parent.mkdir(parents=True, exist_ok=True)
    log.reindex(columns=FORECAST_COLS).to_csv(FORECAST_LOG, index=False)

    n_backfilled = log["actual_mw"].notna().sum()
    print(f"Wrote {len(log)} row(s) -> {FORECAST_LOG} ({n_backfilled} with a known actual/residual)")


if __name__ == "__main__":
    main()
