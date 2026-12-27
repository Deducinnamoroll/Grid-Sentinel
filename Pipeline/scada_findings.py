"""Long-run and hourly findings: the legacy era, corridors, seasonality, solar hours and what drives peak demand."""

import numpy as np
import pandas as pd
from dashboard_common import DATASET_DIR, STUDY1_DIR, _load_module, clean_records, gain_share
from sklearn.metrics import precision_recall_curve
from study2_io import load_study2


def build_era1_monthly():
    """Reproduces 04_era1_ramp_characterization.ipynb's monthly aggregation
    from the 36MB study1_hourly.csv, without shipping that file to the browser."""
    hourly = pd.read_csv(DATASET_DIR / "study1_hourly.csv")
    hourly["datetime"] = pd.to_datetime(hourly["datetime"], format="%Y-%m-%d %H:%M:%S")
    hourly["date"] = hourly["datetime"].dt.normalize()
    daily = pd.read_csv(DATASET_DIR / "study1_daily.csv", parse_dates=["date"])

    hourly = hourly[hourly["date"].dt.year.between(2019, 2022)].copy()
    daily_era1 = daily[daily["date"].dt.year.between(2019, 2022)][["date", "share_res_pct"]]

    DEMAND_COL = "National Hourly Demand"
    hourly = hourly.sort_values("datetime").reset_index(drop=True)
    hourly["ramp"] = hourly[DEMAND_COL].diff()

    daily_ramp = hourly.groupby(hourly["date"].dt.date)["ramp"].apply(lambda x: x.abs().max())
    daily_ramp = daily_ramp.reset_index()
    daily_ramp.columns = ["date", "ramp_magnitude"]
    daily_ramp["date"] = pd.to_datetime(daily_ramp["date"])

    threshold = hourly["ramp"].abs().quantile(0.9)
    daily_freq = hourly.groupby(hourly["date"].dt.date)["ramp"].apply(lambda x: (x.abs() > threshold).sum())
    daily_freq = daily_freq.reset_index()
    daily_freq.columns = ["date", "ramp_frequency"]
    daily_freq["date"] = pd.to_datetime(daily_freq["date"])

    merged = daily_ramp.merge(daily_freq, on="date").merge(daily_era1, on="date", how="left")
    merged["month"] = merged["date"].dt.to_period("M")
    monthly = (
        merged.groupby("month")
        .agg(
            ramp_magnitude=("ramp_magnitude", "mean"),
            ramp_frequency=("ramp_frequency", "mean"),
            share_res_pct=("share_res_pct", "mean"),
        )
        .reset_index()
    )
    monthly["month"] = monthly["month"].dt.to_timestamp().dt.strftime("%Y-%m-%d")
    return clean_records(monthly)


def build_era2_corridor_corr():
    """Reproduces 00_era2_daily_correlation.ipynb's per-corridor/per-country
    correlation-vs-stress numbers as a small static table."""
    df = pd.read_csv(DATASET_DIR / "study1_daily.csv", parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    era2 = df[(df["date"] >= "2023-01-01") & (df["date"] <= "2024-10-31")].copy()
    IR_COLS = [c for c in df.columns if c.startswith("ir_") and c.endswith("_net_mu")]
    XB_COLS = [c for c in df.columns if c.startswith("xb_net_")]
    era2["stress_pct"] = era2["freq_pct_below_499"] + era2["freq_pct_above_5005"]

    ir_sub = era2.dropna(subset=IR_COLS + ["stress_pct"])
    ir_abs_sum = ir_sub[IR_COLS].abs().sum(axis=1)

    rows = []
    for c in IR_COLS:
        rows.append({"group": "corridor", "name": c, "corr": np.corrcoef(ir_sub[c].abs(), ir_sub["stress_pct"])[0, 1]})
    rows.append(
        {
            "group": "corridor",
            "name": "ALL (summed |ir_net|)",
            "corr": np.corrcoef(ir_abs_sum, ir_sub["stress_pct"])[0, 1],
        }
    )

    xb_win = era2[era2["date"] >= "2023-07-06"].copy()
    xb_sub = xb_win.dropna(subset=XB_COLS + ["stress_pct"])
    for c in XB_COLS:
        v = xb_sub[c].abs()
        corr = np.corrcoef(v, xb_sub["stress_pct"])[0, 1] if v.std() > 0 else float("nan")
        rows.append({"group": "cross_border", "name": c, "corr": corr})
    rows.append(
        {
            "group": "cross_border",
            "name": "ALL (summed |xb_net|)",
            "corr": np.corrcoef(xb_sub[XB_COLS].abs().sum(axis=1), xb_sub["stress_pct"])[0, 1],
        }
    )

    out_df = pd.DataFrame(rows).dropna(subset=["corr"])
    return clean_records(out_df)


def _load_study2_base_df(f):
    """Common Era-3 EDA setup shared by every finding below -- same four
    calls 01_eda.ipynb opens with."""
    scada = load_study2(parse_dates=True)
    scada = scada.sort_values(["date", "time"]).reset_index(drop=True)
    df = f.drop_bad_days(scada)
    df = f.add_datetime(df)
    df = f.add_violation_label(df)
    df = f.add_ramp_label(df)
    df = f.add_time_features(df)
    return df


def build_hour_dow_heatmap(df):
    """Reproduces 01_eda.ipynb's appendix cell: violations concentrate hardest
    on Sunday, while ramp-shocks show the OPPOSITE day-of-week pattern -- the
    decoupling finding."""
    viol = df.pivot_table(index="dow", columns="hour", values="violation", aggfunc="mean")
    ramp = df.pivot_table(index="dow", columns="hour", values="ramp", aggfunc="mean")
    return {
        "hours": [int(h) for h in viol.columns],
        "violation": viol.values.tolist(),
        "ramp": ramp.values.tolist(),
    }


def build_month_seasonality(df):
    by_month = df.groupby("month")[["violation", "ramp"]].mean().reset_index()
    return clean_records(by_month)


def build_solar_hour_rates(df):
    by_solar = df.groupby("is_solar_hr")[["violation", "ramp"]].mean()
    return {
        "nonSolar": {"violation": by_solar.loc[0, "violation"], "ramp": by_solar.loc[0, "ramp"]},
        "solar": {"violation": by_solar.loc[1, "violation"], "ramp": by_solar.loc[1, "ramp"]},
    }


def build_res_share_findings(df):
    """Reproduces two 01_eda.ipynb findings: (1) violation rate rises
    monotonically with RES share, pooled -- the project's strongest single
    piece of SCADA-resolution evidence for its central thesis; (2) the pooled
    ramp-rate-vs-RES-share relationship reverses sign once season is
    controlled for (rank RES share within each month first)."""
    df = df.copy()
    df["res_bin"] = pd.qcut(df["share_res_pct"], 5, duplicates="drop")
    pooled = df.groupby("res_bin", observed=True)[["violation", "ramp"]].mean().reset_index(drop=True)
    pooled.insert(0, "quintile", ["Q1 (low)", "Q2", "Q3", "Q4", "Q5 (high)"][: len(pooled)])

    df["res_rank_in_month"] = df.groupby("month")["share_res_pct"].rank(pct=True)
    df["res_bin_within_month"] = pd.cut(df["res_rank_in_month"], 5, labels=False)
    within_month = (
        df.groupby("res_bin_within_month", observed=True)[["violation", "ramp"]].mean().reset_index(drop=True)
    )
    within_month.insert(0, "quintile", ["Q1 (low)", "Q2", "Q3", "Q4", "Q5 (high)"][: len(within_month)])

    return {
        "pooledViolationByResShare": clean_records(pooled[["quintile", "violation"]]),
        "rampReversal": clean_records(
            pd.DataFrame(
                {
                    "quintile": pooled["quintile"],
                    "pooled": pooled["ramp"],
                    "withinMonth": within_month["ramp"],
                }
            )
        ),
    }


def build_feature_importance(study2_f):
    """Freshly retrains all three models (same procedure as the baseline
    notebooks -- time-aware split, same hyperparameters) purely to extract
    feature_importances_. Training takes seconds on this data size (same
    rationale predict.py documents for retraining fresh on every run)."""
    import lightgbm as lgb

    study1_f = _load_module("study1_features", STUDY1_DIR / "features.py")

    # --- Study 1: demand forecast, same 2-day horizon as ML/Study1/predict.py ---
    daily = pd.read_csv(DATASET_DIR / "study1_daily.csv", parse_dates=["date"])
    daily = daily.sort_values("date").reset_index(drop=True)
    feat_df = study1_f.build_feature_table(daily)
    feat_df = study1_f.make_ahead_target(feat_df, horizon=2)
    TARGET = study1_f.TARGET
    feature_cols = [
        c
        for c in feat_df.columns
        if c.startswith(f"{TARGET}_lag")
        or c.startswith(f"{TARGET}_roll")
        or c in ("dow", "month", "year", "is_weekend", "day_of_year")
    ]
    # The live model's weather inputs (observed weather, as it is trained), so
    # the chart shows the model that runs (added 2026-12-23; it had no weather).
    study1_wx = _load_module("study1_weather", STUDY1_DIR / "weather.py")
    wx_path = DATASET_DIR / "weather_daily.csv"
    if wx_path.exists():
        wx = study1_wx.national_weather(pd.read_csv(wx_path, parse_dates=["date"]))
        feat_df["target_date"] = feat_df["date"] + pd.Timedelta(days=2)
        feat_df = study1_wx.weather_features(feat_df, made_wx=wx, target_wx=wx, vars_=study1_wx.MODEL_VARS)
        feature_cols = feature_cols + study1_wx.MODEL_FEATURES
    feat_df = feat_df.dropna(subset=[f"{TARGET}_lag365", TARGET]).reset_index(drop=True)
    train = feat_df[feat_df["year"] <= 2022]
    val = feat_df[feat_df["year"] == 2023]
    X_train, y_train = train[feature_cols], train[TARGET] - train[f"{TARGET}_today"]
    X_val, y_val = val[feature_cols], val[TARGET] - val[f"{TARGET}_today"]
    model1 = lgb.LGBMRegressor(n_estimators=500, learning_rate=0.05, random_state=42, verbosity=-1)
    model1.fit(X_train, y_train, eval_set=[(X_val, y_val)], callbacks=[lgb.early_stopping(30, verbose=False)])
    study1_importance = gain_share(model1, feature_cols)

    # --- Study 2: violation + ramp-shock classifiers ---
    scada = load_study2(parse_dates=True)
    scada = scada.sort_values(["date", "time"]).reset_index(drop=True)
    feat_df2 = study2_f.build_feature_table(scada)

    def train_classifier(target):
        df = feat_df2.dropna(subset=[target]).copy()
        train = df[(df["date"] >= "2024-11-04") & (df["date"] <= "2025-06-30")]
        val = df[(df["date"] >= "2025-07-01") & (df["date"] <= "2025-12-31")]
        cols, params = study2_f.model_spec(target)  # the live model's inputs and settings
        model = lgb.LGBMClassifier(random_state=42, verbosity=-1, deterministic=True, force_row_wise=True, **params)
        model.fit(
            train[cols],
            train[target],
            eval_set=[(val[cols], val[target])],
            eval_metric="average_precision",
            callbacks=[lgb.early_stopping(50, verbose=False)],
        )
        imp = gain_share(model, cols)

        # Best-F1 threshold selected on VAL, not on TEST/live data -- same
        # methodology-fix pattern as 03_violation_baseline.ipynb (2026-07-14):
        # picking the threshold on the same data it's later applied to is a
        # hindsight-optimistic leak. This is genuinely out-of-sample.
        proba_val = model.predict_proba(val[cols])[:, 1]
        precision_val, recall_val, thresh_val = precision_recall_curve(val[target], proba_val)
        f1s_val = 2 * precision_val * recall_val / (precision_val + recall_val + 1e-12)
        best_idx_val = np.nanargmax(f1s_val[:-1])
        # The live risk log holds Platt-calibrated probabilities (since
        # 2026-11-12), so express the threshold on that scale: Platt is
        # monotonic, so this is the same VAL-selected cut point.
        best_threshold = float(study2_f.fit_platt(proba_val, val[target])([thresh_val[best_idx_val]])[0])

        return imp, best_threshold

    violation_importance, violation_threshold = train_classifier("violation_lead")
    ramp_importance, ramp_threshold = train_classifier("ramp_lead")

    return {
        "study1Demand": clean_records(study1_importance),
        "study2Violation": clean_records(violation_importance),
        "study2Ramp": clean_records(ramp_importance),
        "thresholds": {"violation": violation_threshold, "ramp": ramp_threshold},
    }
