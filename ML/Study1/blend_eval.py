"""
blend_eval.py -- the published weekday fix against ours, and a blend
(added 2026-12-23). Changes nothing; prints only.

The weekday bias and a fix for it were published before us: let the effect of
recent demand differ by weekday (Clements, Hurn and Li 2016). This puts that
fix, and other ways to handle the bias, on the live model's 2-day-ahead test:
same features, day-ahead weather forecasts, holiday correction and fixed
split as paper_eval.py part 1 (train 2019-2022, 2023 to stop training, test 2024 on).

    LightGBM            the live model before its weekday correction
    weekday step        the same, starting from today plus the average change
                        between these two weekdays over the last 8 weeks
    last week           the same, starting from the same weekday last week
    less regularised    LightGBM with bigger trees and smaller leaves
    ridge, weekday lag  a linear model in which today's peak and last week's
                        have a separate effect for each weekday
    blend               the plain average of LightGBM and that ridge; equal
                        weights, not tuned

Each is given with and without our correction for recent same-weekday errors.
"spread" is the standard deviation of the seven weekdays' mean signed errors.

--areas repeats LightGBM against the blend for each region and state, none of
which had a part in choosing the blend: same split, that area's own weather
where it has any, penalty 1 throughout. As live, the ridge is trained on days
with every input present, and a day missing one keeps the LightGBM's forecast.
p-values are Holm-adjusted over all areas.

--rolling retrains both models every 28 days on everything known (paper_eval.py
part 3), then compares the ranges built on each forecast's errors (part 4).

Usage:
    python ML/Study1/blend_eval.py          # about 30 seconds
    python ML/Study1/blend_eval.py --areas  # about 40 seconds; --write also refreshes
                                            # area_results.json, which the dashboard shows
    python ML/Study1/blend_eval.py --rolling  # about 1 minute
"""

import sys
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from backtest import HORIZON, REPO, load, weekday_bias
from features import TARGET, weekday_lags
from paper_common import LGB, ape, dm_test, holm_bh
from predict import RIDGE_ALPHA, WEEKDAY_K, WEEKDAY_MIN, WEEKDAY_SHRINK
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from weather import MODEL_FEATURES, MODEL_VARS, weather_features

warnings.filterwarnings("ignore")
LIVE = "LightGBM + correction"


def weekday_step(by, made, target, weeks=8):
    """Mean relative change from made weekday to target weekday over the last
    `weeks` weeks. Every value used is from the made day or earlier."""
    gap = pd.Timedelta(days=HORIZON)
    out = np.full(len(made), np.nan)
    for i, t in enumerate(target):
        r = [
            by.get(t - pd.Timedelta(days=7 * k), np.nan) / by.get(t - gap - pd.Timedelta(days=7 * k), np.nan) - 1
            for k in range(1, weeks + 1)
        ]
        if np.isfinite(r).any():
            out[i] = np.nanmean(r)
    return out


def main():
    daily, feat, base, actual_wx, fc_wx, factors = load()
    Xa = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx, vars_=MODEL_VARS)
    Xf = weather_features(feat, made_wx=actual_wx, target_wx=fc_wx, vars_=MODEL_VARS)
    u = (
        (feat.date >= "2024-01-01").values
        & Xa[MODEL_FEATURES].notna().all(axis=1).values
        & Xf[MODEL_FEATURES].notna().all(axis=1).values
    )
    Xa, Xf = Xa[base + MODEL_FEATURES], Xf[base + MODEL_FEATURES]
    today, actual, by = feat[f"{TARGET}_today"].values, feat[TARGET].values, daily.set_index("date")[TARGET]
    last_week = (feat.target_date - pd.Timedelta(days=7)).map(by).values
    fin = np.isfinite(actual) & np.isfinite(today)
    tr = (feat.date <= "2022-12-31").values & fin
    va = ((feat.date > "2022-12-31") & (feat.date <= "2023-12-31")).values & fin

    def trees(start, **kw):
        y = actual - start
        a, b = tr & np.isfinite(y), va & np.isfinite(y)
        m = lgb.LGBMRegressor(n_estimators=1000, **LGB, **kw).fit(
            Xa[a], y[a], eval_set=[(Xa[b], y[b])], callbacks=[lgb.early_stopping(50, verbose=False)]
        )
        return (m.predict(Xf[u]) + start[u]) * factors[u]

    dow = feat.date.dt.dayofweek.values
    A, B = (weekday_lags(X, dow, today, last_week) for X in (Xa, Xf))
    full_a, full_b = (X.notna().all(axis=1).values & np.isfinite(last_week) for X in (Xa, Xf))
    rows = tr & full_a  # the ridge needs every input
    sc, y = StandardScaler().fit(A[rows]), actual - today
    ridge = Ridge(alpha=RIDGE_ALPHA).fit(sc.transform(A[rows]), y[rows])
    step = np.nan_to_num(weekday_step(by, feat.date, feat.target_date))

    arms = {
        "LightGBM": trees(today),
        "weekday step": trees(today * (1 + step)),
        "last week": trees(last_week),
        "less regularised": trees(today, num_leaves=63, min_child_samples=5),
        "ridge, weekday lag": (ridge.predict(sc.transform(B[u])) + today[u]) * factors[u],
    }
    print(f"test days missing a ridge input, kept on the LightGBM: {(~full_b[u]).sum()}")
    arms["ridge, weekday lag"] = np.where(full_b[u], arms["ridge, weekday lag"], arms["LightGBM"])
    arms["blend"] = (arms["LightGBM"] + arms["ridge, weekday lag"]) / 2
    a, made, target = actual[u], feat.date[u].values, feat.target_date[u]
    for k in list(arms):
        arms[k + " + correction"] = weekday_bias(
            made, target.values, arms[k], a, k=WEEKDAY_K, shrink=WEEKDAY_SHRINK, min_n=WEEKDAY_MIN
        )
    ok = np.all([np.isfinite(p) for p in arms.values()] + [np.isfinite(a)], axis=0)
    wd, yr = target.dt.dayofweek.values, target.dt.year.values
    live = ape(a, arms[LIVE])[ok]
    print(f"{ok.sum()} test days, {target[ok].min().date()} to {target[ok].max().date()}")
    print(
        f"{'':<34}{'MAPE':>6}{'RMSE':>7}{'spread':>8}   "
        + "".join(f"{y_:>6}" for y_ in np.unique(yr))
        + "   DM against live (p)"
    )
    for k, p in sorted(arms.items(), key=lambda kv: ape(a, kv[1])[ok].mean()):
        e = ape(a, p)
        spread = pd.Series(((p - a) / a * 100)[ok]).groupby(wd[ok]).mean().std(ddof=0)
        tail = "(live)"
        if k != LIVE:
            _, dm, pv = dm_test(e[ok], live)
            tail = f"{dm:+.2f} ({pv:.2g})"
        print(
            f"{k:<34}{e[ok].mean():>5.2f}%{np.sqrt(np.mean((p - a)[ok] ** 2)):>7,.0f}{spread:>8.2f}   "
            + "".join(f"{e[ok & (yr == y_)].mean():>6.2f}" for y_ in np.unique(yr))
            + f"   {tail}"
        )
    gi = pd.read_csv(REPO / "Dataset/gridindia_forecast_error_daily.csv", parse_dates=["date"])
    gi = gi[gi["measure"] == "peak"].set_index("date")["da_demand_err_pct"]
    for k in (LIVE, "blend + correction"):
        j = pd.concat(
            [pd.Series(ape(a, arms[k]), index=target.values, name="ours"), gi.rename("nldc")], axis=1, join="inner"
        ).dropna()
        print(
            f"Against Grid-India, {len(j)} days: {k} {j.ours.mean():.2f}%, Grid-India {j.nldc.mean():.2f}%, ours closer on {(j.ours < j.nldc).mean():.0%}"
        )


def refit(j, f0, y, step=28):
    """Forecast changes for made days f0 to f0 + step: LightGBM, and its average with the ridge."""
    known = (j["tdate"] < f0) & np.isfinite(y)
    test = (j["made"] >= f0) & (j["made"] < f0 + pd.Timedelta(days=step)) & j["have"]
    if not test.any():
        return None
    val = known & (j["tdate"] >= f0 - pd.Timedelta(days=365))
    par = {**LGB, "n_jobs": 2}
    m = lgb.LGBMRegressor(n_estimators=2000, **par).fit(
        j["Xa"][known & ~val],
        y[known & ~val],
        eval_set=[(j["Xa"][val], y[val])],
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    m = lgb.LGBMRegressor(n_estimators=max(m.best_iteration_, 50), **par).fit(j["Xa"][known], y[known])
    tree = m.predict(j["Xf"][test])
    rows = known & j["full_a"]
    sc = StandardScaler().fit(j["A"][rows])
    line = (
        Ridge(alpha=RIDGE_ALPHA).fit(sc.transform(j["A"][rows]), y[rows]).predict(sc.transform(j["B"][test].fillna(0)))
    )
    return np.flatnonzero(test), tree, np.where(j["full_b"][test], (tree + line) / 2, tree)


def rolling():
    from joblib import Parallel, delayed
    from paper_areas import part4

    daily, feat, base, actual_wx, fc_wx, factors = load()
    Xa = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx, vars_=MODEL_VARS)
    Xf = weather_features(feat, made_wx=actual_wx, target_wx=fc_wx, vars_=MODEL_VARS)
    have = Xf[MODEL_FEATURES].notna().all(axis=1).values
    Xa, Xf = Xa[base + MODEL_FEATURES], Xf[base + MODEL_FEATURES]
    today, actual, dow = feat[f"{TARGET}_today"].values, feat[TARGET].values, feat.date.dt.dayofweek.values
    last_week = (feat.target_date - pd.Timedelta(days=7)).map(daily.set_index("date")[TARGET]).values
    j = {"made": feat.date.values, "tdate": feat.target_date.values, "Xa": Xa, "Xf": Xf, "have": have}
    j["A"], j["B"] = (pd.DataFrame(weekday_lags(X, dow, today, last_week)) for X in (Xa, Xf))
    j["full_a"], j["full_b"] = (X.notna().all(axis=1).values & np.isfinite(last_week) for X in (Xa, Xf))
    starts = pd.date_range("2024-01-01", feat["date"].max() + pd.Timedelta(days=1), freq="28D")
    done = [r for r in Parallel(n_jobs=4)(delayed(refit)(j, f0, actual - today) for f0 in starts) if r]
    y, fin = actual - today, np.isfinite(actual - today)
    tr = (feat.date <= "2022-12-31").values & fin
    va = ((feat.date > "2022-12-31") & (feat.date <= "2023-12-31")).values & fin
    best = (
        lgb.LGBMRegressor(n_estimators=1000, **LGB)
        .fit(Xa[tr], y[tr], eval_set=[(Xa[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
        .best_iteration_
    )
    errors = {}
    for k, name in ((1, "LightGBM"), (2, "blend")):
        p = np.full(len(feat), np.nan)
        for r in done:
            p[r[0]] = (r[k] + today[r[0]]) * factors[r[0]]
        ro = pd.DataFrame({"made": feat["date"], "target": feat["target_date"], "actual": actual, "p": p}).dropna()
        ro = ro.sort_values("target").reset_index(drop=True)
        ro["pred"] = weekday_bias(
            ro.made.values,
            ro.target.values,
            ro.p.values,
            ro.actual.values,
            k=WEEKDAY_K,
            shrink=WEEKDAY_SHRINK,
            min_n=WEEKDAY_MIN,
        )
        errors[name] = ape(ro.actual, ro.pred)
        print(
            f"\n=== {name} + correction, retrained every 28 days: {len(ro)} forecasts, MAPE {errors[name].mean():.2f}%"
        )
        part4(
            {
                "ro": ro,
                "va": va,
                "tr": tr,
                "actual": actual,
                "today": today,
                "Xa": Xa,
                "factors": factors,
                "best_iter": best,
            }
        )
    _, dm, pv = dm_test(errors["blend"].values, errors["LightGBM"].values)
    print(f"\nblend against LightGBM: DM {dm:+.2f} (p {pv:.2g})")


def one_area(name, kind, series, col, wx):
    """Error of each arm on one region or state. wx: (observed, day-ahead) weather or None."""
    from backtest import AREA_VARS, CALENDAR, HolidayCorrection, build_feature_table, feature_names, make_ahead_target

    feat = make_ahead_target(build_feature_table(series, col=col), horizon=HORIZON, col=col)
    feat["target_date"] = feat["date"] + pd.Timedelta(days=HORIZON)
    cols = [c for c in feat.columns if c.startswith((f"{col}_lag", f"{col}_roll")) or c in CALENDAR]
    feat = feat.dropna(subset=[f"{col}_lag365", col, f"{col}_today"])
    feat = feat[feat[col] > 0].reset_index(drop=True)
    Xa = Xf = feat[cols]
    usable = np.ones(len(feat), bool)
    if wx is not None:
        cols = cols + feature_names(AREA_VARS)
        Xa, Xf = (weather_features(feat, made_wx=wx[0], target_wx=w, vars_=AREA_VARS)[cols] for w in wx)
        usable = Xf[feature_names(AREA_VARS)].notna().all(axis=1).values
    by = series.set_index("date")[col]
    corr = HolidayCorrection(by)
    fac = np.array([corr.factor(d, t) for d, t in zip(feat.date, feat.target_date)])
    today, actual, dow = feat[f"{col}_today"].values, feat[col].values, feat.date.dt.dayofweek.values
    y = actual - today
    tr = (feat.date <= "2022-12-31").values
    va = ((feat.date > "2022-12-31") & (feat.date <= "2023-12-31")).values
    te = (feat.date >= "2024-01-01").values & usable
    if tr.sum() < 365 or va.sum() < 100 or te.sum() < 365:
        return None
    m = lgb.LGBMRegressor(n_estimators=1000, n_jobs=2, **LGB).fit(
        Xa[tr], y[tr], eval_set=[(Xa[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)]
    )
    tree = m.predict(Xf[te])
    last_week = (feat.target_date - pd.Timedelta(days=7)).map(by).values
    A, B = (weekday_lags(X, dow, today, last_week) for X in (Xa, Xf))
    full_a, full_b = (X.notna().all(axis=1).values & np.isfinite(last_week) for X in (Xa, Xf))
    ridge = {}
    for how, rows in (("complete", tr & full_a), ("zero", tr)):
        sc = StandardScaler().fit(A[rows])
        ridge[how] = Ridge(alpha=RIDGE_ALPHA).fit(sc.transform(A[rows]), y[rows]).predict(sc.transform(B[te]))
    mix = np.where(full_b[te], (tree + ridge["complete"]) / 2, tree)
    out = {
        "area": name,
        "kind": kind,
        "n": int(te.sum()),
        "gaps": int((~full_b[te]).sum()),
        "naive": ape(actual[te], today[te]).mean(),
    }
    made, target = feat.date[te].values, feat.target_date[te].values
    e = {}
    for arm, p in (("tree", tree), ("blend", mix), ("zero", (tree + ridge["zero"]) / 2)):
        p = (p + today[te]) * fac[te]
        e[arm] = ape(actual[te], p)
        e[arm + "+wd"] = ape(
            actual[te], weekday_bias(made, target, p, actual[te], k=WEEKDAY_K, shrink=WEEKDAY_SHRINK, min_n=WEEKDAY_MIN)
        )
    out.update({k: v.mean() for k, v in e.items()})
    _, out["dm"], out["p"] = dm_test(e["blend+wd"], e["tree+wd"])
    _, out["dm_wd"], out["p_wd"] = dm_test(e["blend+wd"], e["blend"])
    from predict_states import WEEKDAY_SKIP

    live = e["blend+wd" if wx is not None and name not in WEEKDAY_SKIP else "blend"]  # as predict_states.py
    out["live"] = live.mean()
    _, out["dm_naive"], out["p_naive"] = dm_test(live, ape(actual[te], today[te]))
    return out


def areas():
    from joblib import Parallel, delayed
    from weather import area_weather

    sys.path.insert(0, str(REPO / "Pipeline"))
    from build_dashboard_data import STATE_RENAME
    from predict_states import load_state_series

    obs = pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"])
    fc = pd.read_csv(REPO / "Dataset/weather_forecast_d1.csv", parse_dates=["target_date"]).rename(
        columns={"target_date": "date"}
    )
    daily = (
        pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    )
    wx = lambda names: (area_weather(obs, names), area_weather(fc, names))
    jobs = []
    for r in ("NR", "WR", "SR", "ER", "NER"):
        col = f"max_demand_met_{r.lower()}_mw"
        jobs.append((r, "region", daily[["date", col]], col, wx(obs.loc[obs.region == r, "state"].unique())))
    raw = {STATE_RENAME.get(s, s): s for s in obs["state"].unique()}
    wide = load_state_series()
    for s in wide.columns:
        series = pd.DataFrame({"date": wide.index, "max_demand_met_mw": wide[s].values})
        jobs.append(
            (
                s,
                "state" if s in raw else "state, no weather",
                series,
                "max_demand_met_mw",
                wx([raw[s]]) if s in raw else None,
            )
        )
    t = pd.DataFrame([r for r in Parallel(n_jobs=4)(delayed(one_area)(*j) for j in jobs) if r])
    t["holm"], t["holm_naive"] = holm_bh(t["p"])[0], holm_bh(t["p_naive"])[0]
    pd.set_option("display.width", 200, "display.max_columns", 30)
    print(t.drop(columns=["p", "p_wd", "p_naive"]).round(3).to_string(index=False))
    for kind, g in t.groupby("kind", sort=False):
        print(
            f"{kind}, {len(g)}: median {g['tree+wd'].median():.2f}% -> {g['blend+wd'].median():.2f}% (naive {g.naive.median():.2f}%); "
            f"blend better in {(g['blend+wd'] < g['tree+wd']).sum()}; after Holm better {((g.holm < 0.05) & (g.dm < 0)).sum()}, "
            f"worse {((g.holm < 0.05) & (g.dm > 0)).sum()}; beats naive {((g.holm_naive < 0.05) & (g.dm_naive < 0)).sum()}; "
            f"weekday correction helps the blend in {(g['blend+wd'] < g.blend).sum()}"
        )
    if "--write" in sys.argv:
        import json

        res = {
            "run": pd.Timestamp.today().strftime("%Y-%m-%d"),
            "source": "ML/Study1/blend_eval.py --areas",
            "areas": {
                x.area: {
                    "kind": x.kind,
                    "n": int(x.n),
                    "naive": round(x.naive, 2),
                    "model": round(x.live, 2),
                    "beats_naive": bool(x.holm_naive < 0.05 and x.dm_naive < 0),
                }
                for x in t.itertuples()
            },
        }
        (REPO / "ML/Study1/area_results.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    (areas if "--areas" in sys.argv else rolling if "--rolling" in sys.argv else main)()
