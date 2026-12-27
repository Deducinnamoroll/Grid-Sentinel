"""Parts 1 to 3: accuracy against the baselines, by season, and prediction intervals."""

import lightgbm as lgb
import numpy as np
import pandas as pd
from backtest import HORIZON, REPO, weekday_bias
from features import TARGET
from paper_common import LGB, ape, dm_test
from predict import WEEKDAY_K, WEEKDAY_MIN, WEEKDAY_SHRINK
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from weather import MODEL_FEATURES


def sarima_forecasts(daily: pd.DataFrame, made: pd.Series) -> np.ndarray:
    """Seasonal ARIMA(1,1,1)(1,0,1)7 on log peak, fitted on 2019-2023, then run
    over the whole series with those parameters (no refit); for each made day,
    the 2-step forecast from the data up to it."""
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    raw = daily.set_index("date")[TARGET].asfreq("D")
    s = np.log(raw.where(raw > 0))  # 2020-03-24 is stored as 0 MW
    s = s[s.index >= "2019-01-01"]
    # Parameters from a gap-filled copy (the start-value routine cannot take the
    # 59 missing days); the filter below then runs over the real series, gaps and all.
    train = s[s.index <= "2023-12-31"].interpolate()
    fit = SARIMAX(train, order=(1, 1, 1), seasonal_order=(1, 0, 1, 7)).fit(disp=False)
    full = fit.apply(s)
    pos = {d: i for i, d in enumerate(s.index)}
    out = np.full(len(made), np.nan)
    for j, d in enumerate(made):
        i = pos.get(d)
        if i is None or i + HORIZON >= len(s):
            continue
        # dynamic is an offset from start: 0 = forecast from data up to the made day only
        p = full.get_prediction(start=i + 1, end=i + HORIZON, dynamic=0)
        out[j] = np.exp(p.predicted_mean.iloc[-1])
    return out


def part1(ctx):
    feat, today, actual, factors, u = ctx["feat"], ctx["today"], ctx["actual"], ctx["factors"], ctx["usable"]
    tr, va = ctx["tr"], ctx["va"]
    Xb, Xa, Xf = ctx["Xb"], ctx["Xa"], ctx["Xf"]
    y = actual - today

    def lgbm(X):
        m = lgb.LGBMRegressor(n_estimators=1000, **LGB)
        m.fit(X[tr], y[tr], eval_set=[(X[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
        return m

    m_b, m_w = lgbm(Xb), lgbm(Xa)
    ctx["best_iter"] = m_w.best_iteration_
    raw_b = m_b.predict(Xb[u]) + today[u]
    raw_w = m_w.predict(Xf[u]) + today[u]

    by_date = ctx["daily"].set_index("date")[TARGET]
    seas = (feat.loc[u, "target_date"] - pd.Timedelta(days=7)).map(by_date).values

    fin = np.isfinite(y)  # a few made days are themselves gaps
    rtr, rva = tr & fin, va & fin
    Xtr, Xva, Xte = Xa[rtr].fillna(0), Xa[rva].fillna(0), Xf[u].fillna(0)
    sc = StandardScaler().fit(Xtr)
    best = min(
        (np.mean(np.abs(Ridge(alpha=a).fit(sc.transform(Xtr), y[rtr]).predict(sc.transform(Xva)) - y[rva])), a)
        for a in (0.1, 1, 10, 100, 1000)
    )[1]
    ridge = Ridge(alpha=best).fit(sc.transform(Xtr), y[rtr])
    lin = (ridge.predict(sc.transform(Xte)) + today[u]) * factors[u]

    print("  fitting the seasonal ARIMA ...", flush=True)
    sar = sarima_forecasts(ctx["daily"], feat.loc[u, "date"]) * factors[u]

    arms = {
        "Naive (made day's peak)": today[u],
        "Seasonal naive (a week before)": seas,
        "Seasonal ARIMA + holiday": sar,
        f"Ridge, weather + holiday (alpha {best:g})": lin,
        "LightGBM, base": raw_b,
        "LightGBM + holiday": raw_b * factors[u],
        "LightGBM + weather": raw_w,
        "LightGBM + weather + holiday": raw_w * factors[u],
    }
    # The live forecast also takes out half the recent same-weekday bias
    # (predict.weekday_correction, part 8), measured on the model's own errors.
    arms["+ weekday correction (live)"] = weekday_bias(
        feat.loc[u, "date"].values,
        feat.loc[u, "target_date"].values,
        arms["LightGBM + weather + holiday"],
        actual[u],
        k=WEEKDAY_K,
        shrink=WEEKDAY_SHRINK,
        min_n=WEEKDAY_MIN,
    )
    a = actual[u]
    months = feat.loc[u, "target_date"].dt.month.values
    ok = np.all([np.isfinite(v) for v in arms.values()], axis=0)
    full = ape(a, arms["+ weekday correction (live)"])
    td = feat.loc[u, "target_date"]
    print(f"\n1. BASELINES AND ABLATION  {ok.sum()} test days ({td[ok].min().date()} to {td[ok].max().date()})")
    print(f"{'arm':<42}{'MAPE':>7}{'Apr-Jun':>9}{'RMSE MW':>9}   DM vs live (p)")
    for k, p in arms.items():
        e = ape(a, p)
        rmse = np.sqrt(np.mean((a[ok] - p[ok]) ** 2))
        tail = ""
        if not k.endswith("(live)"):
            _, dm, pv = dm_test(e[ok], full[ok])
            tail = f"   {dm:+6.2f} ({pv:.1g})"
        print(f"{k:<42}{e[ok].mean():>6.2f}%{e[ok & np.isin(months, [4, 5, 6])].mean():>8.2f}%{rmse:>9,.0f}{tail}")
    ctx["full_ape"] = pd.Series(full, index=td.values)
    ctx["live_pred"] = arms["+ weekday correction (live)"]
    ctx["model_pred"] = arms["LightGBM + weather + holiday"]


def part2(ctx):
    gi = pd.read_csv(REPO / "Dataset/gridindia_forecast_error_daily.csv", parse_dates=["date"])
    gi = gi[gi["measure"] == "peak"].set_index("date")["da_demand_err_pct"]
    j = pd.concat([ctx["full_ape"].rename("ours"), gi.rename("nldc")], axis=1, join="inner").dropna().sort_index()
    diff, dm, p = dm_test(j.ours.values, j.nldc.values)
    _, dm7, p7 = dm_test(j.ours.values, j.nldc.values, h=8)
    print(f"\n2. AGAINST GRID-INDIA  {len(j)} days, {j.index.min().date()} to {j.index.max().date()}")
    print(
        f"  ours {j.ours.mean():.2f}%  NLDC {j.nldc.mean():.2f}%  difference {diff:+.2f} points, "
        f"ours closer on {(j.ours < j.nldc).mean():.0%} of days"
    )
    print(f"  DM {dm:+.2f} (p {p:.2g}); with 7 lags for autocorrelation, {dm7:+.2f} (p {p7:.2g})")
    for y_, g in j.groupby(j.index.year):
        print(f"  {y_}: {len(g)} days, ours {g.ours.mean():.2f}% NLDC {g.nldc.mean():.2f}%")


def part3(ctx, start="2024-01-01", step=28):
    feat, today, actual, factors = ctx["feat"], ctx["today"], ctx["actual"], ctx["factors"]
    Xa, Xf = ctx["Xa"], ctx["Xf"]
    y = actual - today
    tdate = feat["target_date"]
    pred = np.full(len(feat), np.nan)
    have_fc = Xf[MODEL_FEATURES].notna().all(axis=1).values
    for f0 in pd.date_range(start, feat["date"].max() + pd.Timedelta(days=1), freq=f"{step}D"):
        f1 = f0 + pd.Timedelta(days=step)
        known = (tdate < f0).values & np.isfinite(y)
        test = ((feat["date"] >= f0) & (feat["date"] < f1)).values & have_fc
        if not test.any():
            continue
        val = known & (tdate >= f0 - pd.Timedelta(days=365)).values
        m = lgb.LGBMRegressor(n_estimators=2000, **LGB)
        m.fit(
            Xa[known & ~val],
            y[known & ~val],
            eval_set=[(Xa[val], y[val])],
            callbacks=[lgb.early_stopping(50, verbose=False)],
        )
        m2 = lgb.LGBMRegressor(n_estimators=max(m.best_iteration_, 50), **LGB).fit(Xa[known], y[known])
        pred[test] = (m2.predict(Xf[test]) + today[test]) * factors[test]
    ro = pd.DataFrame({"made": feat["date"], "target": tdate, "actual": actual, "model_pred": pred}).dropna()
    ro = ro.sort_values("target").reset_index(drop=True)
    ro["pred"] = weekday_bias(
        ro.made.values,
        ro.target.values,
        ro.model_pred.values,
        ro.actual.values,
        k=WEEKDAY_K,
        shrink=WEEKDAY_SHRINK,
        min_n=WEEKDAY_MIN,
    )
    ro["ape"] = ape(ro.actual, ro.pred)
    ctx["ro"] = ro
    t = ro[ro.target >= "2024-01-01"]
    j = pd.concat([t.set_index("target")["ape"].rename("ro"), ctx["full_ape"].rename("fixed")], axis=1, join="inner")
    print(f"\n3. ROLLING ORIGIN  retrained every {step} days from {start}; {len(ro)} forecasts")
    print(f"  2024 on, same {len(j)} days: rolling {j.ro.mean():.2f}%  fixed split {j.fixed.mean():.2f}%")
    for y_, g in ro.groupby(ro.target.dt.year):
        print(f"  {y_}: {len(g)} days, MAPE {g.ape.mean():.2f}%")
    _, dm, p = dm_test(j.ro.values, j.fixed.values)
    print(f"  DM rolling vs fixed {dm:+.2f} (p {p:.2g})")
