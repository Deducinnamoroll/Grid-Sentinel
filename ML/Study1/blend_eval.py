"""
blend_eval.py -- the published weekday fix against ours, and a blend
(added 2026-12-23). Changes nothing; prints only.

The weekday bias and a fix for it were published before us: let the effect of
recent demand differ by weekday (Clements, Hurn and Li 2016). This puts that
fix, and other ways to handle the bias, on the live model's 2-day-ahead test:
same features, day-ahead weather forecasts, holiday correction and fixed
split as paper_eval.py part 1 (train 2019-2022, 2023 to stop training and pick
the ridge penalty, test 2024 on).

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

Usage:
    python ML/Study1/blend_eval.py      # about 30 seconds
"""

import warnings

from paper_eval import *  # noqa: F401,F403  (sets the path; same loaders and tests)
from features import weekday_lags
from paper_eval import LGB, WEEKDAY_K, WEEKDAY_MIN, WEEKDAY_SHRINK, ape, dm_test

warnings.filterwarnings("ignore")
LIVE = "LightGBM + correction"


def weekday_step(by, made, target, weeks=8):
    """Mean relative change from made weekday to target weekday over the last
    `weeks` weeks. Every value used is from the made day or earlier."""
    gap = pd.Timedelta(days=HORIZON)
    out = np.full(len(made), np.nan)
    for i, t in enumerate(target):
        r = [by.get(t - pd.Timedelta(days=7 * k), np.nan) / by.get(t - gap - pd.Timedelta(days=7 * k), np.nan) - 1
             for k in range(1, weeks + 1)]
        if np.isfinite(r).any():
            out[i] = np.nanmean(r)
    return out


def main():
    daily, feat, base, actual_wx, fc_wx, factors = load()
    Xa = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx, vars_=MODEL_VARS)
    Xf = weather_features(feat, made_wx=actual_wx, target_wx=fc_wx, vars_=MODEL_VARS)
    u = ((feat.date >= "2024-01-01").values & Xa[MODEL_FEATURES].notna().all(axis=1).values
         & Xf[MODEL_FEATURES].notna().all(axis=1).values)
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
            Xa[a], y[a], eval_set=[(Xa[b], y[b])], callbacks=[lgb.early_stopping(50, verbose=False)])
        return (m.predict(Xf[u]) + start[u]) * factors[u]

    dow = feat.date.dt.dayofweek.values
    A, B = (weekday_lags(X, dow, today, last_week) for X in (Xa, Xf))
    sc, y = StandardScaler().fit(A[tr]), actual - today
    fit = lambda a: Ridge(alpha=a).fit(sc.transform(A[tr]), y[tr])
    alpha = min((0.1, 1, 10, 100, 1000), key=lambda a: np.abs(fit(a).predict(sc.transform(A[va])) - y[va]).mean())
    step = np.nan_to_num(weekday_step(by, feat.date, feat.target_date))

    arms = {
        "LightGBM": trees(today),
        "weekday step": trees(today * (1 + step)),
        "last week": trees(last_week),
        "less regularised": trees(today, num_leaves=63, min_child_samples=5),
        "ridge, weekday lag": (fit(alpha).predict(sc.transform(B[u])) + today[u]) * factors[u],
    }
    arms["blend"] = (arms["LightGBM"] + arms["ridge, weekday lag"]) / 2
    a, made, target = actual[u], feat.date[u].values, feat.target_date[u]
    for k in list(arms):
        arms[k + " + correction"] = weekday_bias(made, target.values, arms[k], a, k=WEEKDAY_K, shrink=WEEKDAY_SHRINK, min_n=WEEKDAY_MIN)
    ok = np.all([np.isfinite(p) for p in arms.values()] + [np.isfinite(a)], axis=0)
    wd, yr = target.dt.dayofweek.values, target.dt.year.values
    live = ape(a, arms[LIVE])[ok]
    print(f"{ok.sum()} test days, {target[ok].min().date()} to {target[ok].max().date()}; ridge penalty {alpha:g}, chosen on 2023")
    print(f"{'':<34}{'MAPE':>6}{'RMSE':>7}{'spread':>8}   " + "".join(f"{y_:>6}" for y_ in np.unique(yr)) + "   DM against live (p)")
    for k, p in sorted(arms.items(), key=lambda kv: ape(a, kv[1])[ok].mean()):
        e = ape(a, p)
        spread = pd.Series(((p - a) / a * 100)[ok]).groupby(wd[ok]).mean().std(ddof=0)
        tail = "(live)"
        if k != LIVE:
            _, dm, pv = dm_test(e[ok], live)
            tail = f"{dm:+.2f} ({pv:.2g})"
        print(f"{k:<34}{e[ok].mean():>5.2f}%{np.sqrt(np.mean((p - a)[ok] ** 2)):>7,.0f}{spread:>8.2f}   "
              + "".join(f"{e[ok & (yr == y_)].mean():>6.2f}" for y_ in np.unique(yr)) + f"   {tail}")
    gi = pd.read_csv(REPO / "Dataset/gridindia_forecast_error_daily.csv", parse_dates=["date"])
    gi = gi[gi["measure"] == "peak"].set_index("date")["da_demand_err_pct"]
    for k in (LIVE, "blend + correction"):
        j = pd.concat([pd.Series(ape(a, arms[k]), index=target.values, name="ours"), gi.rename("nldc")], axis=1, join="inner").dropna()
        print(f"Against Grid-India, {len(j)} days: {k} {j.ours.mean():.2f}%, Grid-India {j.nldc.mean():.2f}%, ours closer on {(j.ours < j.nldc).mean():.0%}")


if __name__ == "__main__":
    main()
