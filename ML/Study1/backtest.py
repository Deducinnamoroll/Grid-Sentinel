"""
backtest.py -- Two tests of the national peak-demand forecast (added 2026-12-23):
does weather make it more accurate, and can it give an honest range?

Same split as 03_baseline.ipynb (train 2019-2022, validation 2023 for early
stopping and for calibrating ranges, test 2024 on), same 2-day horizon and
holiday correction as the live predict.py.

1. Weather. Three arms, scored on the same test days:
     base       the live model's features (lags, rolling means, calendar)
     oracle     + weather, using the weather that actually happened on the
                target day: an upper bound no live forecast can reach
     forecast   + weather, using only the one-day-ahead forecast of the target
                day (weather_forecast_d1.csv): what the live model would have
   Only `forecast` is a fair comparison with `base`. Test days with no stored
   day-ahead weather forecast are dropped from every arm.

2. Ranges (80%: the actual should fall inside on about 4 days in 5).
     quantile   LightGBM fitted to the 10th and 90th percentiles
     conformal  the point forecast plus or minus the 80th percentile of its
                absolute percentage error over the validation year
   Scored by coverage on the test years (close to 80% is right; well above is
   too wide, below is overconfident) and by average width.

3. Against Grid-India. NLDC publishes the error of its own day-ahead forecast
   of each day's peak (Dataset/gridindia_forecast_error_daily.csv, rows with
   measure = peak: 2023-10-01 to 2026-01-13). The base model's error on the
   same days, 2024 on, is set beside it. NLDC's forecast is made the day
   before; ours is made from data a day older (two days ahead), so the
   comparison favours NLDC on lead time. NLDC's figure is as it reports it.

Usage:
    python ML/Study1/backtest.py
"""

import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import HolidayCorrection, TARGET, build_feature_table, make_ahead_target  # noqa: E402
from weather import WEATHER_FEATURES, national_weather, weather_features  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
HORIZON = 2
CALENDAR = ("dow", "month", "year", "is_weekend", "day_of_year")
LEVEL = 0.80


def load():
    daily = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    feat = make_ahead_target(build_feature_table(daily), horizon=HORIZON)
    feat["target_date"] = feat["date"] + pd.Timedelta(days=HORIZON)
    base_cols = [c for c in feat.columns if c.startswith((f"{TARGET}_lag", f"{TARGET}_roll")) or c in CALENDAR]
    feat = feat.dropna(subset=[f"{TARGET}_lag365", TARGET]).reset_index(drop=True)
    actual_wx = national_weather(pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"]))
    fc_path = REPO / "Dataset/weather_forecast_d1.csv"
    fc_wx = None
    if fc_path.exists():
        fc_wx = national_weather(pd.read_csv(fc_path, parse_dates=["target_date"]).rename(columns={"target_date": "date"}))
    corr = HolidayCorrection(daily.set_index("date")[TARGET])
    factors = np.array([corr.factor(d, t) for d, t in zip(feat["date"], feat["target_date"])])
    return daily, feat, base_cols, actual_wx, fc_wx, factors


def main():
    daily, feat, base_cols, actual_wx, fc_wx, factors = load()
    with_actual = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx)
    with_fc = weather_features(feat, made_wx=actual_wx, target_wx=fc_wx) if fc_wx is not None else None

    tr = (feat["date"] <= "2022-12-31").values
    va = ((feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")).values
    te = (feat["date"] >= "2024-01-01").values
    usable = te & with_actual[WEATHER_FEATURES].notna().all(axis=1).values
    if with_fc is not None:
        usable &= with_fc[WEATHER_FEATURES].notna().all(axis=1).values

    today = feat[f"{TARGET}_today"].values
    y = feat[TARGET].values - today  # the model predicts the change from the made day

    def fit(X, alpha=None):
        kw = dict(n_estimators=1000, learning_rate=0.03, random_state=42, verbosity=-1)
        if alpha is not None:
            kw.update(objective="quantile", alpha=alpha)
        m = lgb.LGBMRegressor(**kw)
        m.fit(X[tr], y[tr], eval_set=[(X[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
        return m

    def to_mw(m, X, rows):
        return (m.predict(X[rows]) + today[rows]) * factors[rows]

    actual = feat[TARGET].values
    Xb = feat[base_cols]
    Xa = with_actual[base_cols + WEATHER_FEATURES]
    Xf = with_fc[base_cols + WEATHER_FEATURES] if with_fc is not None else None
    m_base, m_wx = fit(Xb), fit(Xa)

    preds = {"naive (made day's peak)": today[usable] * factors[usable], "base": to_mw(m_base, Xb, usable),
             "oracle weather": to_mw(m_wx, Xa, usable)}
    if Xf is not None:
        preds["forecast weather"] = to_mw(m_wx, Xf, usable)

    a = actual[usable]
    months = feat.loc[usable, "target_date"].dt.month.values
    print(f"1. WEATHER  test days: {usable.sum()} of {te.sum()} (the rest have no stored day-ahead weather forecast)")
    print(f"{'arm':<26}{'MAPE':>7}{'Apr-Jun':>9}{'Dec-Feb':>9}{'P90 err':>9}")
    for k, p in preds.items():
        e = np.abs(a - p) / a * 100
        print(f"{k:<26}{e.mean():>6.2f}%{e[np.isin(months, [4, 5, 6])].mean():>8.2f}%"
              f"{e[np.isin(months, [12, 1, 2])].mean():>8.2f}%{np.percentile(e, 90):>8.2f}%")

    # 2. Ranges, for the base model and (when a fair weather arm exists) the weather model.
    print(f"\n2. RANGES  {LEVEL:.0%} target, same test days")
    print(f"{'model / method':<34}{'coverage':>9}{'avg width':>11}{'width %':>9}")
    lo_q, hi_q = (1 - LEVEL) / 2, 1 - (1 - LEVEL) / 2
    arms = [("base", Xb, Xb, m_base)] + ([("forecast weather", Xa, Xf, m_wx)] if Xf is not None else [])
    for name, Xtrain, Xtest, m in arms:
        q_lo, q_hi = fit(Xtrain, lo_q), fit(Xtrain, hi_q)
        lo, hi = to_mw(q_lo, Xtest, usable), to_mw(q_hi, Xtest, usable)
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        cov = np.mean((a >= lo) & (a <= hi))
        print(f"{name + ', quantile':<34}{cov:>8.1%}{np.mean(hi - lo):>10,.0f}{np.mean((hi - lo) / a) * 100:>8.1f}%")
        val_pct = np.abs(actual[va] - to_mw(m, Xtrain, va)) / to_mw(m, Xtrain, va)
        k = np.quantile(val_pct, LEVEL)
        p = to_mw(m, Xtest, usable)
        lo, hi = p * (1 - k), p * (1 + k)
        cov = np.mean((a >= lo) & (a <= hi))
        print(f"{name + ', conformal (+/-' + f'{k*100:.1f}%)':<34}{cov:>8.1%}{np.mean(hi - lo):>10,.0f}{np.mean((hi - lo) / a) * 100:>8.1f}%")

    gi_path = REPO / "Dataset/gridindia_forecast_error_daily.csv"
    if gi_path.exists():
        gi = pd.read_csv(gi_path, parse_dates=["date"])
        gi = gi[gi["measure"] == "peak"].set_index("date")["da_demand_err_pct"]
        ours = pd.Series(np.abs(actual[te] - to_mw(m_base, Xb, te)) / actual[te] * 100,
                         index=feat.loc[te, "target_date"].values)
        arms3 = {"ours": ours}
        if Xf is not None:
            ok = te & with_fc[WEATHER_FEATURES].notna().all(axis=1).values
            arms3["ours_wx"] = pd.Series(np.abs(actual[ok] - to_mw(m_wx, Xf, ok)) / actual[ok] * 100,
                                         index=feat.loc[ok, "target_date"].values)
        j = pd.concat([v.rename(k) for k, v in arms3.items()] + [gi.rename("nldc")], axis=1, join="inner").dropna()
        print(f"\n3. AGAINST GRID-INDIA  {len(j)} days, {j.index.min().date()} to {j.index.max().date()}")
        print(f"{'forecast':<34}{'mean':>7}{'median':>8}")
        print(f"{'NLDC day-ahead (as published)':<34}{j.nldc.mean():>6.2f}%{j.nldc.median():>7.2f}%")
        print(f"{'ours, base model (two days ahead)':<34}{j.ours.mean():>6.2f}%{j.ours.median():>7.2f}%")
        print(f"ours closer on {(j.ours < j.nldc).mean():.0%} of days")
        if "ours_wx" in j:
            print(f"{'ours, with forecast weather':<34}{j.ours_wx.mean():>6.2f}%{j.ours_wx.median():>7.2f}%")
            print(f"with weather, ours closer on {(j.ours_wx < j.nldc).mean():.0%} of days")

    imp = pd.Series(m_wx.feature_importances_, index=base_cols + WEATHER_FEATURES).sort_values(ascending=False)
    print("\nTop features (split count), weather model:\n" + imp.head(10).to_string())


if __name__ == "__main__":
    main()
