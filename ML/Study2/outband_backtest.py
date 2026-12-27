"""
outband_backtest.py -- A daily alternative to the 15-minute violation classifier
(added 2026-12-23).

The slot classifier asks "will frequency leave 49.7-50.2 Hz in the next hour?",
an event in about 3% of slots, and reaches PR-AUC 0.15. This asks a broader,
daily question: what share of the day after tomorrow will frequency spend
outside the normal band of 49.9-50.05 Hz? That is the "time out of band"
figure the dashboard reports, about 24% of the day on average since 2024.

Same split and horizon as Study 1's backtest: train 2019-2022, validation 2023
for early stopping, test 2024 on, forecast made on day D for day D+2. Arms:

  30-day mean   the last 30 days' average: the baseline to beat
  model         lags, rolling means, calendar, generation mix, demand
  + weather     the same, plus the target day's weather: observed (oracle)
                and one-day-ahead forecast (fair), as in backtest.py

Usage:
    python ML/Study2/outband_backtest.py
"""

import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "ML" / "Study1"))
from weather import WEATHER_FEATURES, national_weather, weather_features  # noqa: E402

HORIZON = 2
TARGET = "outband_pct"


def build(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.set_index("date").asfreq("D")
    f = pd.DataFrame(index=d.index)
    f["ob"] = 100 - d["freq_pct_499_5005"]
    f["below"] = d["freq_pct_below_499"]
    f["fvi"] = d["freq_fvi"]
    f["res"] = d["share_res_pct"]
    f["solar_share"] = d["solar_gen_total_mu"] / d["gen_total_mu"] * 100
    f["peak"] = d["max_demand_met_total_mw"]
    f["evening_gap"] = (
        d["evening_peak_demand_total_mw"] - d["solar_hr_peak_mw"]
    )  # evening demand above the solar-hours peak
    f["shortage"] = d["energy_shortage_total_mu"]
    for c in ["ob", "below", "fvi", "res", "solar_share", "peak", "evening_gap", "shortage"]:
        f[f"{c}_d0"] = f[c]
        f[f"{c}_r7"] = f[c].rolling(7, min_periods=5).mean()
    for c in ["ob"]:
        f[f"{c}_d1"] = f[c].shift(1)
        f[f"{c}_d6"] = f[c].shift(6)
        f[f"{c}_r30"] = f[c].rolling(30, min_periods=20).mean()
        f[f"{c}_s30"] = f[c].rolling(30, min_periods=20).std()
    out = f.reset_index().rename(columns={"index": "date"})
    out["target_date"] = out["date"] + pd.Timedelta(days=HORIZON)
    out[TARGET] = out["target_date"].map(f["ob"])
    t = out["target_date"]
    out["dow"], out["month"], out["doy"] = t.dt.dayofweek, t.dt.month, t.dt.dayofyear
    return out.dropna(subset=["ob_r30"])


FEATURES = [
    f"{c}_{s}"
    for c in ["ob", "below", "fvi", "res", "solar_share", "peak", "evening_gap", "shortage"]
    for s in ("d0", "r7")
] + ["ob_d1", "ob_d6", "ob_r30", "ob_s30", "dow", "month", "doy"]


def main():
    daily = pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date")
    feat = build(daily).dropna(subset=[TARGET])
    actual_wx = national_weather(pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"]))
    fc_path = REPO / "Dataset/weather_forecast_d1.csv"
    fc_wx = (
        national_weather(pd.read_csv(fc_path, parse_dates=["target_date"]).rename(columns={"target_date": "date"}))
        if fc_path.exists()
        else None
    )
    wa = weather_features(feat, actual_wx, actual_wx)
    wf = weather_features(feat, actual_wx, fc_wx) if fc_wx is not None else None

    tr = feat["date"] <= "2022-12-31"
    va = (feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")
    te = feat["date"] >= "2024-01-01"
    usable = te & wa[WEATHER_FEATURES].notna().all(axis=1)
    if wf is not None:
        usable &= wf[WEATHER_FEATURES].notna().all(axis=1)
    y = feat[TARGET]

    def fit(X):
        m = lgb.LGBMRegressor(
            n_estimators=2000,
            learning_rate=0.02,
            num_leaves=15,
            min_child_samples=30,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            random_state=42,
            verbosity=-1,
        )
        m.fit(
            X[tr],
            y[tr],
            eval_set=[(X[va], y[va])],
            eval_metric="l1",
            callbacks=[lgb.early_stopping(100, verbose=False)],
        )
        return m

    a = y[usable].values
    preds = {"30-day mean": feat.loc[usable, "ob_r30"].values, "today's value": feat.loc[usable, "ob_d0"].values}
    m0 = fit(feat[FEATURES])
    preds["model"] = m0.predict(feat.loc[usable, FEATURES])
    cols = FEATURES + WEATHER_FEATURES
    m1 = fit(wa[cols])
    preds["+ weather (oracle)"] = m1.predict(wa.loc[usable, cols])
    if wf is not None:
        preds["+ weather (forecast)"] = m1.predict(wf.loc[usable, cols])

    hi = a >= np.percentile(y[tr | va], 90)  # the worst tenth of days, by training-era standards
    print(
        f"Test days: {usable.sum()} (of {te.sum()}); mean out of band {a.mean():.1f}% of the day; {hi.sum()} high-stress days"
    )
    print(f"{'arm':<24}{'MAE':>7}{'R2':>7}{'MAE on high days':>18}")
    for k, p in preds.items():
        err = np.abs(a - p)
        r2 = 1 - ((a - p) ** 2).sum() / ((a - a.mean()) ** 2).sum()
        print(f"{k:<24}{err.mean():>6.2f}{r2:>7.2f}{err[hi].mean():>18.2f}")
    imp = pd.Series(m1.feature_importances_, index=cols).sort_values(ascending=False)
    print("\nTop features (split count), weather model:\n" + imp.head(12).to_string())


if __name__ == "__main__":
    main()
