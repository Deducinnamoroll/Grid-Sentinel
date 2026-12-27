"""Forecast tabs: states, risk, calibration and model scores."""

import json

import numpy as np
import pandas as pd
from dashboard_common import DATASET_DIR, REPO_ROOT, _fnum, clean_records
from scada_findings import (
    build_feature_importance,
    build_hour_dow_heatmap,
    build_month_seasonality,
    build_res_share_findings,
    build_solar_hour_rates,
)
from supply_views import STATE_RENAME

# --- State forecasts (States tab, added 2026-11-12) ---------------------------

# Per-state backtest verdicts from ML/Study1/blend_eval.py --areas --write (fixed
# split, test days from 2024, the live recipe; beats_naive: it beat repeating the
# made day's peak, Diebold-Mariano, Holm-adjusted over 38 areas, 5%).
AREA_RESULTS = REPO_ROOT / "ML" / "Study1" / "area_results.json"


def _state_backtest() -> dict:
    if not AREA_RESULTS.exists():
        return {}
    areas = json.loads(AREA_RESULTS.read_text(encoding="utf-8"))["areas"]
    return {k: v for k, v in areas.items() if v["kind"].startswith("state")}


def build_state_forecast(recent_days=90):
    """Per state: the latest forecast, live accuracy of the logged forecasts
    against two naive baselines read from the data (repeat the latest known
    day; the same weekday a week before the target), and the last
    `recent_days` target days of forecast vs actual. In the 2026 backtest the
    model beat both baselines in 22 of 33 states and was level with repeating
    the latest day in most of the rest, so both are shown per state.
    From Dataset/predictions/state_forecast.csv (ML/Study1/predict_states.py)."""
    path = DATASET_DIR / "predictions" / "state_forecast.csv"
    if not path.exists():
        return {}
    log = pd.read_csv(path, parse_dates=["target_date", "prediction_made_date"])
    s3 = pd.read_csv(DATASET_DIR / "study3_states.csv", parse_dates=["date"])
    s3["state"] = s3["state"].replace(STATE_RENAME)
    wide = s3.groupby(["date", "state"])["max_demand_met_mw"].sum(min_count=1).unstack("state")
    bt = _state_backtest()
    out = {}
    for state, g in log.groupby("state"):
        g = g.sort_values("target_date")
        latest = g.iloc[-1]
        sc = g.dropna(subset=["actual_mw"])
        sc = sc[sc["actual_mw"] > 0]
        col = wide[state] if state in wide else pd.Series(dtype=float)

        def naive_mape(values):
            ok = values.notna()
            if not ok.any():
                return None
            return _fnum(((values[ok] - sc.loc[ok, "actual_mw"]).abs() / sc.loc[ok, "actual_mw"]).mean() * 100, 2)

        live = None
        if len(sc):
            live = {
                "n": int(len(sc)),
                "mape": _fnum((sc["residual_mw"].abs() / sc["actual_mw"]).mean() * 100, 2),
                "latestDayMape": naive_mape(sc["prediction_made_date"].map(lambda t: col.get(t))),
                "lastWeekMape": naive_mape(sc["target_date"].map(lambda t: col.get(t - pd.Timedelta(days=7)))),
                "from": sc["target_date"].min().strftime("%Y-%m-%d"),
            }
        r = g[g["target_date"] > g["target_date"].max() - pd.Timedelta(days=recent_days)]
        out[state] = {
            "latest": {
                "target": latest["target_date"].strftime("%Y-%m-%d"),
                "predicted": _fnum(latest["predicted_mw"], 0),
                "lower": _fnum(latest.get("lower_mw"), 0),
                "upper": _fnum(latest.get("upper_mw"), 0),
            },
            "live": live,
            "backtest": (
                {"mape": bt[state]["model"], "naive": bt[state]["naive"], "beatsNaive": bt[state]["beats_naive"]}
                if state in bt
                else None
            ),
            "recent": {
                "date": r["target_date"].dt.strftime("%Y-%m-%d").tolist(),
                "forecast": [_fnum(v, 0) for v in r["predicted_mw"]],
                "actual": [_fnum(v, 0) for v in r["actual_mw"]],
                "lower": [_fnum(v, 0) for v in r.get("lower_mw", pd.Series(np.nan, index=r.index))],
                "upper": [_fnum(v, 0) for v in r.get("upper_mw", pd.Series(np.nan, index=r.index))],
            },
        }
    return out


# --- Models -----------------------------------------------------------------


def compact_risk(risk):
    """Group the 15-min risk log by day: {date: {t, v, r, av, ar}} arrays.
    The frontend expands it back into the original row shape."""
    out = {}
    for date, g in risk.sort_values(["date", "time"]).groupby("date"):
        out[str(date)] = {
            "t": g["time"].tolist(),
            "v": [None if pd.isna(x) else round(float(x), 4) for x in g["violation_prob"]],
            "r": [None if pd.isna(x) else round(float(x), 4) for x in g["ramp_prob"]],
            "av": [None if pd.isna(x) else int(x) for x in g["actual_violation"]],
            "ar": [None if pd.isna(x) else int(x) for x in g["actual_ramp"]],
        }
    return out


def carried_forward_rule(study2_f):
    """The best rule without a model that ML/Study2/shape_audit.py found: carry
    the current frequency forward by the usual change over the next hour's four
    slots, and score by how near it gets to leaving 49.7 to 50.2 Hz."""
    f = pd.read_csv(DATASET_DIR / "study2_scada.csv", usecols=["date", "time", "freq_hz"])
    f["datetime"] = pd.to_datetime(f["date"] + " " + f["time"])
    f = study2_f.add_shape_features(f.drop_duplicates("datetime"))
    f["rule"] = pd.concat(
        [np.maximum(f[f"carried{k}"] - study2_f.FREQ_HIGH, study2_f.FREQ_LOW - f[f"carried{k}"]) for k in range(1, 5)],
        axis=1,
    ).max(axis=1)
    return f[["date", "time", "rule"]]


def build_calibration(risk, thresholds, study2_f):
    """How the live (logged, out-of-sample) risk predictions compare with
    what actually happened: decile reliability bins, plus precision/recall
    at each classifier's VAL-selected threshold. For the violation model,
    also the average precision of the best rule without a model
    (carried_forward_rule), the bar the model has to clear."""
    from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

    risk = risk.merge(carried_forward_rule(study2_f), on=["date", "time"], how="left")
    # Ramp baseline: share of the 7 previous days with a ramp in the hour after
    # this slot (the log's own outcomes, all known by the day before).
    w = risk.pivot_table(index="date", columns="time", values="actual_ramp")
    w.index = pd.to_datetime(w.index)
    w = w.reindex(pd.date_range(w.index.min(), w.index.max()))
    past = w.shift(1).rolling(7, min_periods=4).mean()
    past.index = past.index.strftime("%Y-%m-%d")
    risk = risk.merge(
        past.stack().rename("ramp_same_slot_7d").reset_index().rename(columns={"level_0": "date"}),
        on=["date", "time"],
        how="left",
    )
    out = {}
    for name, prob_col, act_col in (
        ("violation", "violation_prob", "actual_violation"),
        ("ramp", "ramp_prob", "actual_ramp"),
    ):
        d = risk.dropna(subset=[prob_col, act_col])
        if d.empty or d[act_col].nunique() < 2:
            out[name] = None
            continue
        y, p = d[act_col].astype(int), d[prob_col]
        bins = pd.qcut(p.rank(method="first"), 10, labels=False)
        rel = (
            d.assign(bin=bins)
            .groupby("bin")
            .agg(
                predicted=(prob_col, "mean"),
                observed=(act_col, "mean"),
                n=(act_col, "size"),
            )
            .reset_index(drop=True)
        )
        thr = thresholds.get(name)
        flagged = p >= thr
        n_flagged = int(flagged.sum())
        n_pos = int((y == 1).sum())
        tp = int((flagged & (y == 1)).sum())
        out[name] = {
            "n": int(len(d)),
            "positives": n_pos,
            "baseRate": _fnum(y.mean(), 4),
            "auc": _fnum(roc_auc_score(y, p), 3),
            "avgPrecision": _fnum(average_precision_score(y, p), 3),
            "brier": _fnum(brier_score_loss(y, p), 4),
            "baselineAvgPrecision": _fnum(
                average_precision_score(
                    y, d["rule"].fillna(d["rule"].min()) if name == "violation" else d["ramp_same_slot_7d"].fillna(0)
                ),
                3,
            ),
            "baselineLabel": (
                "how close frequency would come to the limits if it changed as it usually does at that hour"
                if name == "violation"
                else "how often the same slot had a ramp in the previous week"
            ),
            "threshold": _fnum(thr, 4),
            "flagged": n_flagged,
            "precision": _fnum(tp / n_flagged, 3) if n_flagged else None,
            "recall": _fnum(tp / n_pos, 3) if n_pos else None,
            "bins": [
                {"predicted": _fnum(r.predicted, 4), "observed": _fnum(r.observed, 4), "n": int(r.n)}
                for r in rel.itertuples()
            ],
        }
    return out


def build_models(era3_df, study2_f):
    forecast = pd.read_csv(DATASET_DIR / "predictions" / "study1_forecast.csv")
    risk = pd.read_csv(DATASET_DIR / "predictions" / "study2_risk.csv")
    fi = build_feature_importance(study2_f)
    regional_path = DATASET_DIR / "predictions" / "study1_regional_forecast.csv"
    regional = pd.read_csv(regional_path) if regional_path.exists() else pd.DataFrame()
    return {
        "regionalForecast": clean_records(regional) if len(regional) else [],
        "asOf": str(risk["date"].max()) if len(risk) else None,
        "forecast": clean_records(forecast),
        "risk": compact_risk(risk),
        "calibration": build_calibration(risk, fi["thresholds"], study2_f),
        "featureImportance": fi,
        "hourDowHeatmap": build_hour_dow_heatmap(era3_df),
        "monthSeasonality": build_month_seasonality(era3_df),
        "solarHourRates": build_solar_hour_rates(era3_df),
        "resShareFindings": build_res_share_findings(era3_df),
    }
