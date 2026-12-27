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

4. Regions and states (--areas, added 2026-12-23). The same base against
   forecast-weather comparison for each region and each state that has
   weather, each with its own states' weather (area_weather), plus the
   coverage of a conformal 80% range set on its validation year.

5. State festivals (--festivals, added 2026-12-23). The holiday correction
   with the central list only, against central plus the area's own state
   holidays (REGION_SUBDIVS, STATE_SUBDIVS; every state's for the national
   forecast), applied to the same frozen model's forecasts. Scored on all
   test days and on the days where the two corrections differ.

Usage:
    python ML/Study1/backtest.py              # national: parts 1 to 3
    python ML/Study1/backtest.py --areas      # regions and states: part 4
    python ML/Study1/backtest.py --festivals  # state festivals: part 5
"""

import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import (
    NATIONAL_WINDOWS,
    REGION_SUBDIVS,
    STATE_SUBDIVS,
    TARGET,  # noqa: E402
    HolidayCorrection,
    build_feature_table,
    make_ahead_target,
)
from weather import (
    AREA_VARS,
    MODEL_VARS,
    area_weather,
    feature_names,
    national_weather,
    weather_features,
)  # noqa: E402
from weather import (
    MODEL_FEATURES as WEATHER_FEATURES,
)

REPO = Path(__file__).resolve().parents[2]
HORIZON = 2
CALENDAR = ("dow", "month", "year", "is_weekend", "day_of_year")
LEVEL = 0.80


def load():
    daily = (
        pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    )
    feat = make_ahead_target(build_feature_table(daily), horizon=HORIZON)
    feat["target_date"] = feat["date"] + pd.Timedelta(days=HORIZON)
    base_cols = [c for c in feat.columns if c.startswith((f"{TARGET}_lag", f"{TARGET}_roll")) or c in CALENDAR]
    feat = feat.dropna(subset=[f"{TARGET}_lag365", TARGET]).reset_index(drop=True)
    actual_wx = national_weather(pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"]))
    fc_path = REPO / "Dataset/weather_forecast_d1.csv"
    fc_wx = None
    if fc_path.exists():
        fc_wx = national_weather(
            pd.read_csv(fc_path, parse_dates=["target_date"]).rename(columns={"target_date": "date"})
        )
    corr = HolidayCorrection(daily.set_index("date")[TARGET], windows=NATIONAL_WINDOWS)
    factors = np.array([corr.factor(d, t) for d, t in zip(feat["date"], feat["target_date"])])
    return daily, feat, base_cols, actual_wx, fc_wx, factors


def main():
    daily, feat, base_cols, actual_wx, fc_wx, factors = load()
    with_actual = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx, vars_=MODEL_VARS)
    with_fc = (
        weather_features(feat, made_wx=actual_wx, target_wx=fc_wx, vars_=MODEL_VARS) if fc_wx is not None else None
    )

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

    preds = {
        "naive (made day's peak)": today[usable] * factors[usable],
        "base": to_mw(m_base, Xb, usable),
        "oracle weather": to_mw(m_wx, Xa, usable),
    }
    if Xf is not None:
        preds["forecast weather"] = to_mw(m_wx, Xf, usable)

    a = actual[usable]
    months = feat.loc[usable, "target_date"].dt.month.values
    print(f"1. WEATHER  test days: {usable.sum()} of {te.sum()} (the rest have no stored day-ahead weather forecast)")
    print(f"{'arm':<26}{'MAPE':>7}{'Apr-Jun':>9}{'Dec-Feb':>9}{'P90 err':>9}")
    for k, p in preds.items():
        e = np.abs(a - p) / a * 100
        print(
            f"{k:<26}{e.mean():>6.2f}%{e[np.isin(months, [4, 5, 6])].mean():>8.2f}%"
            f"{e[np.isin(months, [12, 1, 2])].mean():>8.2f}%{np.percentile(e, 90):>8.2f}%"
        )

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
        print(
            f"{name + ', conformal (+/-' + f'{k * 100:.1f}%)':<34}{cov:>8.1%}{np.mean(hi - lo):>10,.0f}{np.mean((hi - lo) / a) * 100:>8.1f}%"
        )

    gi_path = REPO / "Dataset/gridindia_forecast_error_daily.csv"
    if gi_path.exists():
        gi = pd.read_csv(gi_path, parse_dates=["date"])
        gi = gi[gi["measure"] == "peak"].set_index("date")["da_demand_err_pct"]
        ours = pd.Series(
            np.abs(actual[te] - to_mw(m_base, Xb, te)) / actual[te] * 100, index=feat.loc[te, "target_date"].values
        )
        arms3 = {"ours": ours}
        if Xf is not None:
            ok = te & with_fc[WEATHER_FEATURES].notna().all(axis=1).values
            arms3["ours_wx"] = pd.Series(
                np.abs(actual[ok] - to_mw(m_wx, Xf, ok)) / actual[ok] * 100, index=feat.loc[ok, "target_date"].values
            )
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


def weekday_bias(made, target, pred, actual, k=8, shrink=1.0, min_n=4):
    """Forecasts corrected by the recent mean signed error on the same target
    weekday, using only errors whose target day is on or before the made day."""
    made, target = pd.to_datetime(pd.Series(made)).values, pd.to_datetime(pd.Series(target))
    dow = target.dt.dayofweek.values
    target = target.values
    err = (pred - actual) / actual
    out = pred.astype(float).copy()
    order = np.argsort(target, kind="stable")
    for i in range(len(pred)):
        known = order[target[order] <= made[i]]
        same = known[(dow[known] == dow[i]) & np.isfinite(err[known])][-k:]
        if len(same) >= min_n:
            out[i] = pred[i] / (1 + shrink * err[same].mean())
    return out


def area_eval(series: pd.DataFrame, col: str, actual_wx, fc_wx, errors=False):
    """Base and forecast-weather MAPE on the 2024-on test days that have a
    day-ahead weather forecast, and 80% conformal coverage for each. With
    `errors`, also the per-day absolute percentage errors of naive, base and
    weather (keys naive_ape, base_ape, wx_ape; used by paper_eval.py), of the
    weather model with the national festival windows (wx_win_ape), and of a
    blend of the weather model with holiday-corrected persistence, its weight
    chosen on the validation year from 0, 0.1, ..., 1 (blend_w, blend_ape),
    and of the weather model with the national weekday correction (wx_wd_ape)."""
    feat = make_ahead_target(build_feature_table(series, col=col), horizon=HORIZON, col=col)
    feat["target_date"] = feat["date"] + pd.Timedelta(days=HORIZON)
    base_cols = [c for c in feat.columns if c.startswith((f"{col}_lag", f"{col}_roll")) or c in CALENDAR]
    feat = feat.dropna(subset=[f"{col}_lag365", col]).reset_index(drop=True)
    corr = HolidayCorrection(series.set_index("date")[col])
    fac = np.array([corr.factor(d, t) for d, t in zip(feat["date"], feat["target_date"])])
    wa = weather_features(feat, actual_wx, actual_wx, vars_=AREA_VARS)
    wf = weather_features(feat, actual_wx, fc_wx, vars_=AREA_VARS)
    wcols = feature_names(AREA_VARS)
    tr = (feat["date"] <= "2022-12-31").values
    va = ((feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")).values
    te = (feat["date"] >= "2024-01-01").values & wf[wcols].notna().all(axis=1).values
    today, actual = feat[f"{col}_today"].values, feat[col].values
    y = actual - today
    out = {"n": int(te.sum())}
    if errors:
        out["naive_ape"] = np.abs(actual[te] - today[te]) / actual[te] * 100
        corr_w = HolidayCorrection(series.set_index("date")[col], windows=NATIONAL_WINDOWS)
        fac_w = np.array([corr_w.factor(d, t) for d, t in zip(feat["date"], feat["target_date"])])
    for name, Xtr, Xte in [
        ("base", feat[base_cols], feat[base_cols]),
        ("wx", wa[base_cols + wcols], wf[base_cols + wcols]),
    ]:
        m = lgb.LGBMRegressor(n_estimators=1000, learning_rate=0.03, random_state=42, verbosity=-1)
        m.fit(Xtr[tr], y[tr], eval_set=[(Xtr[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
        pv = (m.predict(Xtr[va]) + today[va]) * fac[va]
        k = np.nanquantile(np.abs(actual[va] - pv) / pv, LEVEL)
        p = (m.predict(Xte[te]) + today[te]) * fac[te]
        out[name] = np.mean(np.abs(actual[te] - p) / actual[te]) * 100
        out[name + "_cov"] = np.mean(np.abs(actual[te] - p) <= k * p)
        out[name + "_k"] = k * 100
        if errors:
            out[name + "_ape"] = np.abs(actual[te] - p) / actual[te] * 100
        if errors and name == "wx":
            raw = m.predict(Xte[te]) + today[te]
            out["wx_win_ape"] = np.abs(actual[te] - raw * fac_w[te]) / actual[te] * 100
            nv, ok = today[va] * fac[va], np.isfinite(actual[va])
            w = min(
                np.round(np.arange(0, 1.01, 0.1), 1),
                key=lambda w_: np.mean(np.abs(actual[va][ok] - (w_ * pv[ok] + (1 - w_) * nv[ok])) / actual[va][ok]),
            )
            out["blend_w"] = float(w)
            pb = w * p + (1 - w) * today[te] * fac[te]
            out["blend_ape"] = np.abs(actual[te] - pb) / actual[te] * 100
            pw = weekday_bias(
                feat.loc[te, "date"].values,
                feat.loc[te, "target_date"].values,
                p,
                actual[te],
                k=26,
                shrink=0.5,
                min_n=4,
            )
            out["wx_wd_ape"] = np.abs(actual[te] - pw) / actual[te] * 100
    return out


def areas():
    sys.path.insert(0, str(REPO / "Pipeline"))
    from build_dashboard_data import STATE_RENAME  # noqa: E402
    from predict_states import load_state_series  # noqa: E402

    actual_raw = pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"])
    fc_raw = pd.read_csv(REPO / "Dataset/weather_forecast_d1.csv", parse_dates=["target_date"]).rename(
        columns={"target_date": "date"}
    )
    daily = (
        pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    )
    rows = []
    for reg in ["NR", "WR", "SR", "ER", "NER"]:
        st = actual_raw.loc[actual_raw["region"] == reg, "state"].unique()
        col = f"max_demand_met_{reg.lower()}_mw"
        res = area_eval(daily[["date", col]], col, area_weather(actual_raw, st), area_weather(fc_raw, st))
        rows.append({"area": reg, "kind": "region", **res})
    wide = load_state_series()
    for raw in sorted(actual_raw["state"].unique()):
        name = STATE_RENAME.get(raw, raw)
        if name not in wide.columns:
            continue
        sdf = pd.DataFrame({"date": wide.index, "max_demand_met_mw": wide[name].values})
        res = area_eval(sdf, "max_demand_met_mw", area_weather(actual_raw, [raw]), area_weather(fc_raw, [raw]))
        rows.append({"area": name, "kind": "state", **res})
    t = pd.DataFrame(rows)
    t["gain_pct"] = (1 - t["wx"] / t["base"]) * 100
    pd.set_option("display.width", 160)
    print(t.round(2).to_string(index=False))
    for kind, g in t.groupby("kind"):
        print(
            f"{kind}: weather better in {(g.wx < g.base).sum()} of {len(g)}; median MAPE {g.base.median():.2f}% -> {g.wx.median():.2f}%;"
            f" coverage with weather median {g.wx_cov.median():.1%}"
        )


def festival_eval(series: pd.DataFrame, col: str, subdivs):
    feat = make_ahead_target(build_feature_table(series, col=col), horizon=HORIZON, col=col)
    feat["target_date"] = feat["date"] + pd.Timedelta(days=HORIZON)
    cols = [c for c in feat.columns if c.startswith((f"{col}_lag", f"{col}_roll")) or c in CALENDAR]
    feat = feat.dropna(subset=[f"{col}_lag365", col]).reset_index(drop=True)
    tr = (feat["date"] <= "2022-12-31").values
    va = ((feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")).values
    te = (feat["date"] >= "2024-01-01").values
    today, actual = feat[f"{col}_today"].values, feat[col].values
    y = actual - today
    m = lgb.LGBMRegressor(n_estimators=1000, learning_rate=0.03, random_state=42, verbosity=-1)
    m.fit(
        feat.loc[tr, cols],
        y[tr],
        eval_set=[(feat.loc[va, cols], y[va])],
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    raw = m.predict(feat.loc[te, cols]) + today[te]
    s = series.set_index("date")[col]
    pairs = list(zip(feat.loc[te, "date"], feat.loc[te, "target_date"]))
    f0 = np.array([c.factor(d, t) for c in [HolidayCorrection(s)] for d, t in pairs])
    f1 = np.array([c.factor(d, t) for c in [HolidayCorrection(s, subdivs)] for d, t in pairs])
    a = actual[te]
    e0, e1 = np.abs(a - raw * f0) / a * 100, np.abs(a - raw * f1) / a * 100
    diff = ~np.isclose(f0, f1)
    return {
        "n": int(te.sum()),
        "central": e0.mean(),
        "with_state": e1.mean(),
        "days_changed": int(diff.sum()),
        "central_on_changed": e0[diff].mean() if diff.any() else np.nan,
        "state_on_changed": e1[diff].mean() if diff.any() else np.nan,
    }


def festivals():
    sys.path.insert(0, str(REPO / "Pipeline"))
    from predict_states import load_state_series  # noqa: E402

    daily = (
        pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    )
    rows = [
        {
            "area": "India",
            "kind": "national",
            **festival_eval(daily[["date", TARGET]], TARGET, sorted(set(STATE_SUBDIVS.values()))),
        }
    ]
    for reg, sub in REGION_SUBDIVS.items():
        col = f"max_demand_met_{reg}_mw"
        rows.append({"area": reg.upper(), "kind": "region", **festival_eval(daily[["date", col]], col, sub)})
    wide = load_state_series()
    for name, code in STATE_SUBDIVS.items():
        if name in wide.columns:
            sdf = pd.DataFrame({"date": wide.index, "max_demand_met_mw": wide[name].values}).dropna()
            rows.append({"area": name, "kind": "state", **festival_eval(sdf, "max_demand_met_mw", [code])})
    t = pd.DataFrame(rows)
    pd.set_option("display.width", 160)
    print(t.round(2).to_string(index=False))
    for kind, g in t.groupby("kind"):
        ch = g[g.days_changed > 0]
        print(
            f"{kind}: {len(ch)} of {len(g)} with changed days; better overall in {(ch.with_state < ch.central).sum()},"
            f" worse in {(ch.with_state > ch.central).sum()}; on changed days, mean {ch.central_on_changed.mean():.2f}% -> {ch.state_on_changed.mean():.2f}%"
        )


if __name__ == "__main__":
    if "--festivals" in sys.argv:
        festivals()
    elif "--areas" in sys.argv:
        areas()
    else:
        main()
