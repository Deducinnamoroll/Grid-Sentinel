"""
paper_eval.py -- The evaluation a paper on the national forecast needs
(added 2026-12-23). Four parts, all on the same 2-day-ahead target as the live
forecast (predict.py), and only with information a live run would have had:
the day-ahead weather forecast, never the weather that happened.

1. Baselines and ablation (fixed split, as backtest.py: train 2019-2022,
   validation 2023, test 2024 on). Naive persistence, seasonal naive (the
   same weekday a week earlier), a seasonal ARIMA, a ridge regression with
   the same features, and LightGBM with and without the holiday correction
   and the weather. Every arm is compared with the full model (LightGBM,
   weather, holiday correction: the live model) by a Diebold-Mariano test on
   absolute percentage error, with the Harvey, Leybourne and Newbold
   small-sample correction.

2. Against Grid-India. The same test of our full model against NLDC's own
   published day-ahead peak error (measure = peak, to 2026-01-13).

3. Rolling origin. Instead of one model trained on 2019-2022, the full model
   is retrained every 28 days on everything known by then (the last year held
   out for early stopping, then refitted on all of it) and forecasts the next
   28 days, from 2024 (the first year with a complete stored day-ahead
   weather forecast; before 2024 it has temperature only). Reported beside
   the fixed split on the same days.

4. Ranges (80%) on the rolling-origin forecasts. 2024 is a burn-in year that
   builds up past errors; ranges are scored from 2025, when the seasonal
   method has a previous year of the same season. Each method sees
   only errors whose actual was known on the made day:
     fixed         +/- the 80th percentile of the validation-year error (2023)
     rolling       +/- the 80th percentile of the last 180 known errors (live)
     seasonal      the same, from known errors whose target fell within 45
                   calendar days of this target's day of the year, in any
                   past year (falls back to rolling with fewer than 60)
     ACI           rolling, with the level adjusted after every scored day
                   (adaptive conformal inference, Gibbs and Candes 2021):
                   alpha <- alpha + gamma * (0.2 - miss), gamma = 0.01
     seasonal+ACI  both
   Scored by coverage overall and in each season, the spread of monthly
   coverage (lower: more even through the year), average width, and the
   interval score (Gneiting and Raftery 2007; lower is better), which charges
   width and, for misses, 2 / 0.2 times the distance outside.

5. Regions and states (added 2026-12-23). For each of the 5 regions and each
   state with weather (backtest.area_eval: the same fixed split, each area's
   own states' weather), a Diebold-Mariano test of weather against no weather
   and of the weather model against naive persistence. With 27 tests, the
   p-values are adjusted for multiple testing (Holm, which controls the
   chance of any false claim; and Benjamini-Hochberg, the false discovery
   rate), and the count significant at 5% after adjustment is reported.
   5b: the same areas with the national festival windows, and with a blend
   of the model and holiday-corrected persistence (weight chosen on 2023).

6. Worst days (added 2026-12-23). The 20 largest errors of the live model in
   part 1, each with what the data says about it: the holiday named for the
   target day (and its correction), the weekday, how unusual the made day
   itself was (its peak against the 7 days before; a low made day drags the
   forecast down), how far the day-ahead weather forecast missed the national
   maximum temperature, the rain that fell, and unserved energy that day. Then
   how the error is spread: the share of all squared error from the worst 5%
   of days, and the mean error by kind of day.

7. Candidate improvements (added 2026-12-23), suggested by part 6, each
   against the live model on the same days and split:
     regional weather  each region's maximum temperature, its change from the
                       made day, and rain (15 features), since national
                       averages hide local heat and storms
     spread            how unevenly the weather moves: the energy-weighted
                       spread of the states' temperature change, the share of
                       energy in states cooling by 3 C or more, and in states
                       forecast 10 mm of rain or more
     festival windows  days around Holi, Dussehra and the two Eids keyed like
                       Diwali's window (HolidayCorrection.WINDOWS)
   Scored overall, in April to June, and on days within two days of a
   festival, with a Diebold-Mariano test against live.

8. Weekday bias (added 2026-12-23). The live model over-forecasts Sundays
   (+1.5% on average, every year) and under-forecasts Tuesdays (-1.4%): a
   Sunday forecast starts from a Friday, a Tuesday one from a Sunday. Each
   forecast is divided by 1 + the mean signed error of the last K forecasts
   for the same target weekday whose actual was known on the made day (at
   least 4), optionally shrunk by half; scored on the fixed-split and the
   rolling-origin forecasts, with a Diebold-Mariano test against no
   correction.

Reproducibility: the run prints the data snapshot it used (last date and a
short SHA-256 of study1_daily.csv and the two weather files) and the library
versions. LightGBM is seeded (random_state 42) and run with deterministic
settings, so the same data and versions give the same numbers; two runs on
2026-12-23 printed identical output.

Usage:
    python ML/Study1/paper_eval.py               # every part, about 5 minutes
    python ML/Study1/paper_eval.py --parts 1,2,6 # some parts (3 is needed by 4)
"""

import hashlib
import platform
import sys
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtest import HORIZON, LEVEL, REPO, load, weekday_bias  # noqa: E402
from features import TARGET  # noqa: E402
from predict import WEEKDAY_K, WEEKDAY_MIN, WEEKDAY_SHRINK  # noqa: E402
from weather import MODEL_FEATURES, MODEL_VARS, WEATHER_FEATURES, weather_features  # noqa: E402

warnings.filterwarnings("ignore")
LGB = dict(learning_rate=0.03, random_state=42, verbosity=-1, deterministic=True, force_row_wise=True)
ALPHA = 1 - LEVEL
SEASONS = {"Apr-Jun": [4, 5, 6], "Jul-Sep": [7, 8, 9], "Oct-Nov": [10, 11], "Dec-Mar": [12, 1, 2, 3]}


def dm_test(loss_a, loss_b, h=HORIZON):
    """Diebold-Mariano on two loss series (a minus b), HLN-corrected, Newey-West
    variance with h-1 lags. Negative statistic: a has lower loss. Returns
    (mean difference, statistic, two-sided p)."""
    d = np.asarray(loss_a, dtype=float) - np.asarray(loss_b, dtype=float)
    n = len(d)
    dc = d - d.mean()
    var = dc @ dc / n
    for k in range(1, h):
        var += 2 * (dc[k:] @ dc[:-k]) / n
    dm = d.mean() / np.sqrt(var / n)
    dm *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return d.mean(), dm, 2 * stats.t.sf(abs(dm), df=n - 1)


def ape(actual, pred):
    return np.abs(actual - pred) / actual * 100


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


def part4(ctx, window=180, min_seasonal=60, gamma=0.01):
    ro = ctx["ro"].sort_values("made").reset_index(drop=True)
    va, actual, today = ctx["va"], ctx["actual"], ctx["today"]
    y = actual - today
    trf = ctx["tr"] & np.isfinite(y)
    m = lgb.LGBMRegressor(n_estimators=ctx["best_iter"], **LGB).fit(ctx["Xa"][trf], y[trf])
    pv = (m.predict(ctx["Xa"][va]) + today[va]) * ctx["factors"][va]
    k_fixed = np.quantile(np.abs(actual[va] - pv) / pv, LEVEL)

    rel = (np.abs(ro.actual - ro.pred) / ro.pred).values  # error as a share of the forecast
    made, target = ro.made.values, ro.target.values
    doy = ro.target.dt.dayofyear.values
    order = np.argsort(target, kind="stable")  # errors become known in target order
    t_sorted, rel_sorted, doy_sorted = target[order], rel[order], doy[order]

    def width(i, level, seasonal):
        n = np.searchsorted(t_sorted, made[i], side="right")  # known on the made day
        if n == 0:
            return np.nan
        if seasonal:
            dd = np.abs(doy_sorted[:n] - doy[i])
            near = np.minimum(dd, 365 - dd) <= 45
            if near.sum() >= min_seasonal:
                return np.quantile(rel_sorted[:n][near], level)
        return np.quantile(rel_sorted[max(0, n - window) : n], level)

    res = {}
    for name, seasonal, adaptive in [
        ("fixed", None, False),
        ("rolling", False, False),
        ("seasonal", True, False),
        ("ACI", False, True),
        ("seasonal+ACI", True, True),
    ]:
        k = np.full(len(ro), np.nan)
        a_t, pending = ALPHA, []  # (target day, miss) not yet known
        for i in range(len(ro)):
            if adaptive:
                pending.sort()
                while pending and pending[0][0] <= made[i]:
                    a_t += gamma * (ALPHA - pending.pop(0)[1])
            lvl = float(np.clip(1 - a_t, 0.5, 0.995))
            k[i] = k_fixed if seasonal is None else width(i, lvl, seasonal)
            if adaptive and np.isfinite(k[i]):
                pending.append((target[i], float(rel[i] > k[i])))
        res[name] = k

    a, p = ro.actual.values, ro.pred.values
    month = ro.target.dt.month.values
    ym = ro.target.dt.to_period("M").values
    rows = np.flatnonzero(ro.target >= "2025-01-01")
    print(f"\n4. RANGES ({LEVEL:.0%}) on the rolling-origin forecasts, {len(rows)} days from 2025 (2024: burn-in)")
    print(
        f"{'method':<15}{'cover':>7}"
        + "".join(f"{s:>9}" for s in SEASONS)
        + f"{'mo. SD':>8}{'width':>8}{'score':>8}   DM score vs rolling (p)"
    )
    common = rows[np.all([np.isfinite(k[rows]) for k in res.values()], axis=0)]

    def daily_score(k, r):
        lo, hi = p[r] * (1 - k[r]), p[r] * (1 + k[r])
        return ((hi - lo) + 2 / ALPHA * (np.maximum(lo - a[r], 0) + np.maximum(a[r] - hi, 0))) / a[r] * 100

    base_score = daily_score(res["rolling"], common)
    for name, k in res.items():
        r = common
        lo, hi = p[r] * (1 - k[r]), p[r] * (1 + k[r])
        inside = (a[r] >= lo) & (a[r] <= hi)
        score = (hi - lo) + 2 / ALPHA * (np.maximum(lo - a[r], 0) + np.maximum(a[r] - hi, 0))
        mo_sd = pd.Series(inside).groupby(ym[r]).mean().std() * 100
        seas = "".join(f"{inside[np.isin(month[r], ms)].mean():>9.0%}" for ms in SEASONS.values())
        tail = ""
        if name != "rolling":
            _, dm, pv = dm_test(daily_score(k, r), base_score)
            tail = f"   {dm:+.2f} ({pv:.2g})"
        print(
            f"{name:<15}{inside.mean():>7.1%}{seas}{mo_sd:>6.1f}pt"
            f"{np.mean((hi - lo) / a[r]) * 100:>7.2f}%{np.mean(score / a[r]) * 100:>7.2f}%{tail}"
        )


def holm_bh(p):
    """Holm and Benjamini-Hochberg adjusted p-values."""
    p = np.asarray(p, dtype=float)
    n, o = len(p), np.argsort(p)
    holm = np.empty(n)
    holm[o] = np.minimum(1, np.maximum.accumulate((n - np.arange(n)) * p[o]))
    bh = np.empty(n)
    bh[o] = np.minimum(1, np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1])
    return holm, bh


def part5(ctx):
    from backtest import area_eval
    from weather import area_weather

    sys.path.insert(0, str(REPO / "Pipeline"))
    from build_dashboard_data import STATE_RENAME  # noqa: E402
    from predict_states import load_state_series  # noqa: E402

    actual_raw = pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"])
    fc_raw = pd.read_csv(REPO / "Dataset/weather_forecast_d1.csv", parse_dates=["target_date"]).rename(
        columns={"target_date": "date"}
    )
    daily = ctx["daily"]
    areas = []
    for reg in ["NR", "WR", "SR", "ER", "NER"]:
        st = actual_raw.loc[actual_raw["region"] == reg, "state"].unique()
        col = f"max_demand_met_{reg.lower()}_mw"
        areas.append((reg, "region", daily[["date", col]], col, st))
    wide = load_state_series()
    for raw in sorted(actual_raw["state"].unique()):
        name = STATE_RENAME.get(raw, raw)
        if name in wide.columns:
            sdf = pd.DataFrame({"date": wide.index, "max_demand_met_mw": wide[name].values})
            areas.append((name, "state", sdf, "max_demand_met_mw", [raw]))
    rows = []
    for name, kind, series, col, st in areas:
        r = area_eval(series, col, area_weather(actual_raw, st), area_weather(fc_raw, st), errors=True)
        ok = np.all([np.isfinite(r[k]) for k in ("naive_ape", "base_ape", "wx_ape", "wx_win_ape", "blend_ape")], axis=0)
        _, dm_w, p_w = dm_test(r["wx_ape"][ok], r["base_ape"][ok])
        _, dm_n, p_n = dm_test(r["wx_ape"][ok], r["naive_ape"][ok])
        _, dm_win, p_win = dm_test(r["wx_win_ape"][ok], r["wx_ape"][ok])
        _, dm_b, p_b = dm_test(r["blend_ape"][ok], r["wx_ape"][ok])
        _, dm_bn, p_bn = dm_test(r["blend_ape"][ok], r["naive_ape"][ok])
        _, dm_wd, p_wd = dm_test(r["wx_wd_ape"][ok], r["wx_ape"][ok])
        rows.append(
            dict(
                area=name,
                kind=kind,
                n=int(ok.sum()),
                naive=r["naive_ape"][ok].mean(),
                base=r["base_ape"][ok].mean(),
                wx=r["wx_ape"][ok].mean(),
                dm_wx=dm_w,
                p_wx=p_w,
                dm_naive=dm_n,
                p_naive=p_n,
                win=r["wx_win_ape"][ok].mean(),
                dm_win=dm_win,
                p_win=p_win,
                blend_w=r["blend_w"],
                blend=r["blend_ape"][ok].mean(),
                dm_blend=dm_b,
                p_blend=p_b,
                dm_blend_naive=dm_bn,
                p_blend_naive=p_bn,
                wd=r["wx_wd_ape"][ok].mean(),
                dm_wd=dm_wd,
                p_wd=p_wd,
            )
        )
    t = pd.DataFrame(rows)
    for c in ("wx", "naive", "blend_naive"):
        t[f"holm_{c}"], t[f"bh_{c}"] = holm_bh(t[f"p_{c}"])
    print(f"\n5. REGIONS AND STATES  {len(t)} areas, fixed split, test days from 2024 with a weather forecast")
    print(
        f"{'area':<18}{'n':>5}{'naive':>8}{'base':>7}{'weather':>9}   DM wx vs base (Holm p)   DM wx vs naive (Holm p)"
    )
    for _, x in t.iterrows():
        print(
            f"{x.area:<18}{x.n:>5}{x.naive:>7.2f}%{x.base:>6.2f}%{x.wx:>8.2f}%   "
            f"{x.dm_wx:+6.2f} ({x.holm_wx:.2g}){'':>9}{x.dm_naive:+6.2f} ({x.holm_naive:.2g})"
        )
    for kind, g in t.groupby("kind", sort=False):
        better = (g.wx < g.base).sum()
        print(
            f"  {kind}s: weather better in {better} of {len(g)}; significant at 5% after adjustment "
            f"(DM < 0): Holm {((g.holm_wx < 0.05) & (g.dm_wx < 0)).sum()}, "
            f"BH {((g.bh_wx < 0.05) & (g.dm_wx < 0)).sum()}; worse and significant (Holm): "
            f"{((g.holm_wx < 0.05) & (g.dm_wx > 0)).sum()}. Beats naive (Holm): "
            f"{((g.holm_naive < 0.05) & (g.dm_naive < 0)).sum()} of {len(g)}"
        )

    print("\n5b. FESTIVAL WINDOWS AND A NAIVE BLEND, same days (blend weight on the model, chosen on 2023)")
    print(
        f"{'area':<18}{'weather':>8}{'+windows':>9}   DM (p){'':>6}{'w':>5}{'blend':>8}   DM vs wx (p)   blend vs naive (Holm p)"
    )
    for _, x in t.iterrows():
        print(
            f"{x.area:<18}{x.wx:>7.2f}%{x.win:>8.2f}%   {x.dm_win:+5.2f} ({x.p_win:.2g}){'':>2}{x.blend_w:>5.1f}"
            f"{x.blend:>7.2f}%   {x.dm_blend:+5.2f} ({x.p_blend:.2g})   {x.dm_blend_naive:+5.2f} ({x.holm_blend_naive:.2g})"
        )
    for kind, g in t.groupby("kind", sort=False):
        print(
            f"  {kind}s: windows better in {(g.win < g.wx).sum()} of {len(g)} (median {g.wx.median():.2f}% -> "
            f"{g.win.median():.2f}%); blend better in {(g.blend < g.wx).sum()}, worse in {(g.blend > g.wx).sum()} "
            f"(median {g.blend.median():.2f}%); blend beats naive (Holm): "
            f"{((g.holm_blend_naive < 0.05) & (g.dm_blend_naive < 0)).sum()} of {len(g)}"
        )
    print(
        f"\n5c. WEEKDAY BIAS CORRECTION BY AREA  (half of the last {26} same-weekday forecasts' mean error, as live nationally)"
    )
    print(f"{'area':<18}{'weather':>8}{'+weekday':>9}   DM (p)")
    for _, x in t.iterrows():
        print(f"{x.area:<18}{x.wx:>7.2f}%{x.wd:>8.2f}%   {x.dm_wd:+5.2f} ({x.p_wd:.2g})")
    t["holm_wd"], t["bh_wd"] = holm_bh(t["p_wd"])
    for kind, g in t.groupby("kind", sort=False):
        print(
            f"  {kind}s: better in {(g.wd < g.wx).sum()} of {len(g)} (median {g.wx.median():.2f}% -> {g.wd.median():.2f}%); "
            f"significant after Holm: better {((g.holm_wd < 0.05) & (g.dm_wd < 0)).sum()}, worse {((g.holm_wd < 0.05) & (g.dm_wd > 0)).sum()}"
        )
    ctx["areas"] = t


def part6(ctx, top=20):
    from features import HolidayCorrection

    feat, u, a = ctx["feat"], ctx["usable"], ctx["actual"][ctx["usable"]]
    pred = ctx["live_pred"]
    td = feat.loc[u, "target_date"].reset_index(drop=True)
    err = (pred - a) / a * 100  # signed: positive = forecast too high
    hol = HolidayCorrection(ctx["daily"].set_index("date")[TARGET]).hol
    near = [
        next(
            (
                f"{n} ({(pd.Timestamp(h) - d).days:+d}d)"
                for h, n in sorted(hol.items())
                if abs((pd.Timestamp(h) - d).days) <= 1
            ),
            "",
        )
        for d in td
    ]
    xa, xf = ctx["Xa"][u].reset_index(drop=True), ctx["Xf"][u].reset_index(drop=True)
    wx_miss = (xf["wx_tmax_c_t"] - xa["wx_tmax_c_t"]).values  # forecast minus observed, deg C
    rain = xa["wx_precip_mm_t"].values  # observed national rain on the target day
    made_anom = (ctx["today"][u] / feat.loc[u, f"{TARGET}_roll7_mean"].values - 1) * 100
    short = td.map(ctx["daily"].set_index("date")["energy_shortage_total_mu"]).values
    fac = ctx["factors"][u]
    order = np.argsort(-np.abs(err))
    ok = np.isfinite(err)
    print(f"\n6. WORST DAYS  the live model's {top} largest errors of {ok.sum()} (part 1, fixed split)")
    print(
        f"{'target day':<12}{'day':<5}{'error':>7}  {'holiday near target (corr.)':<34}{'made day':>9}"
        f"{'tmax fc miss':>13}{'rain mm':>8}{'short MU':>9}"
    )
    for i in order[:top]:
        h = f"{near[i]} ({(fac[i] - 1) * 100:+.0f}%)" if near[i] else ""
        print(
            f"{td[i].date()!s:<12}{td[i].strftime('%a'):<5}{err[i]:>+6.1f}%  {h:<34}{made_anom[i]:>+8.1f}%"
            f"{wx_miss[i]:>+11.1f}C{rain[i]:>8.1f}{short[i]:>9.1f}"
        )
    e2 = err[ok] ** 2
    k = int(np.ceil(0.05 * ok.sum()))
    print(f"  worst 5% of days ({k}) carry {np.sort(e2)[::-1][:k].sum() / e2.sum():.0%} of the squared error")
    ae = np.abs(err)
    is_h = np.array([bool(n) for n in near])
    big_miss = np.abs(wx_miss) >= 1.5
    wet = rain >= np.nanpercentile(rain[ok], 90)
    odd_made = np.abs(made_anom) >= 5
    groups = {
        "holiday within a day of target": is_h,
        "other days": ~is_h,
        "made day 5% or more off its last week": odd_made,
        "made day within 5%": ~odd_made,
        f"wettest 10% of target days ({np.nanpercentile(rain[ok], 90):.1f} mm or more)": wet,
        "weather forecast missed tmax by 1.5C or more": big_miss & ok,
        "weather forecast within 1.5C": ~big_miss & ok,
        "Sunday": (td.dt.dayofweek == 6).values,
        "Monday": (td.dt.dayofweek == 0).values,
        "Apr-Jun": td.dt.month.isin([4, 5, 6]).values,
        "monsoon Jul-Sep": td.dt.month.isin([7, 8, 9]).values,
    }
    for name, m in groups.items():
        m = m & ok
        print(f"  {name:<46}{m.sum():>5} days  mean error {ae[m].mean():.2f}%")
    over = (err[order[:top]] > 0).sum()
    print(f"  of the {top} worst, the forecast was too high on {over} and too low on {top - over}")


def part7(ctx):
    """Candidate improvements against the live model as it was before
    2026-12-23 (national weather only, festival windows off)."""
    from features import HolidayCorrection
    from weather import state_weights

    feat, u, a = ctx["feat"], ctx["usable"], ctx["actual"]
    today, tr, va = ctx["today"], ctx["tr"], ctx["va"]
    y = a - today
    act = pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"])
    fc = pd.read_csv(REPO / "Dataset/weather_forecast_d1.csv", parse_dates=["target_date"]).rename(
        columns={"target_date": "date"}
    )
    w = state_weights()

    def spread(target_raw):
        ww = w / w[w.index.isin(act["state"].unique())].sum()
        ta = target_raw.pivot_table(index="date", columns="state", values="tmax_c")
        ma = act.pivot_table(index="date", columns="state", values="tmax_c")
        rain = target_raw.pivot_table(index="date", columns="state", values="precip_mm")
        st = [c for c in ta.columns if c in ww.index]
        wv = ww.reindex(st).values
        chg = ta.reindex(feat["target_date"])[st].values - ma.reindex(feat["date"])[st].values
        rn = rain.reindex(feat["target_date"])[st].values
        n = np.nansum(np.isfinite(chg) * wv, axis=1)
        mean = np.nansum(chg * wv, axis=1) / n
        sd = np.sqrt(np.nansum((chg - mean[:, None]) ** 2 * wv, axis=1) / n)
        out = pd.DataFrame(
            {
                "sp_chg_sd": sd,
                "sp_cool3": np.nansum((chg <= -3) * wv, axis=1),
                "sp_rain10": np.nansum((rn >= 10) * wv, axis=1),
            },
            index=feat.index,
        )
        out[~np.isfinite(chg).all(axis=1)] = np.nan
        return out

    old_cols = ctx["base_cols"] + WEATHER_FEATURES

    def run(cols=None, extra=None, factors=None):
        Xa, Xf = ctx["Xa"], ctx["Xf"]
        if cols is not None:
            Xa, Xf = Xa[cols], Xf[cols]
        if extra is not None:
            Xa, Xf = pd.concat([Xa, extra[0]], axis=1), pd.concat([Xf, extra[1]], axis=1)
        m = lgb.LGBMRegressor(n_estimators=1000, **LGB)
        m.fit(Xa[tr], y[tr], eval_set=[(Xa[va], y[va])], callbacks=[lgb.early_stopping(50, verbose=False)])
        return (m.predict(Xf[u]) + today[u]) * (ctx["factors"] if factors is None else factors)[u]

    plain = HolidayCorrection(ctx["daily"].set_index("date")[TARGET])
    fac_old = np.array([plain.factor(d, t) for d, t in zip(feat["date"], feat["target_date"])])
    near_fest = np.zeros(len(feat), bool)
    for t_, n_ in plain.hol.items():
        if any(k in n_ for k in ("Holi", "Dussehra", "Id-ul-Fitr", "Id-ul-Zuha", "Diwali")):
            near_fest |= (np.abs((feat["target_date"] - t_).dt.days) <= 2).values
    arms = {
        "before (2026-12-22)": run(old_cols, factors=fac_old),
        "+ regional weather": run(factors=fac_old),
        "+ festival windows": run(old_cols),
        "both (live, before part 8)": ctx["model_pred"],
        "both + spread": run(extra=(spread(act), spread(fc))),
    }
    aa = a[u]
    months = feat.loc[u, "target_date"].dt.month.values
    nf = near_fest[u]
    ok = np.all([np.isfinite(v) for v in arms.values()], axis=0)
    ref = ape(aa, arms["before (2026-12-22)"])
    print(f"\n7. CANDIDATE IMPROVEMENTS  {ok.sum()} test days; {(nf & ok).sum()} within 2 days of a festival")
    print(f"{'arm':<24}{'MAPE':>7}{'Apr-Jun':>9}{'festival':>10}   DM vs before (p)")
    for k, p_ in arms.items():
        e = ape(aa, p_)
        tail = ""
        if not k.startswith("before"):
            _, dm, pv = dm_test(e[ok], ref[ok])
            tail = f"   {dm:+6.2f} ({pv:.2g})"
        print(
            f"{k:<24}{e[ok].mean():>6.2f}%{e[ok & np.isin(months, [4, 5, 6])].mean():>8.2f}%"
            f"{e[ok & nf].mean():>9.2f}%{tail}"
        )


def part8(ctx):
    feat, u = ctx["feat"], ctx["usable"]
    sets = {
        "fixed split": (
            feat.loc[u, "date"].values,
            feat.loc[u, "target_date"].values,
            ctx["model_pred"],
            ctx["actual"][u],
        )
    }
    if "ro" in ctx:
        ro = ctx["ro"]
        sets["rolling origin"] = (ro.made.values, ro.target.values, ro.model_pred.values, ro.actual.values)
    print("\n8. WEEKDAY BIAS CORRECTION  (mean signed error of the last K same-weekday forecasts)")
    print(f"{'forecasts':<16}{'variant':<18}{'MAPE':>7}{'Sunday':>8}{'Tuesday':>9}   DM vs none (p)")
    for name, (m, t, p_, a_) in sets.items():
        ok = np.isfinite(p_) & np.isfinite(a_)
        m, t, p_, a_ = m[ok], t[ok], p_[ok], a_[ok]
        dow = pd.to_datetime(pd.Series(t)).dt.dayofweek.values
        base = ape(a_, p_)
        scored = np.arange(len(p_)) >= 0
        variants = {"none": p_}
        for k in (8, 13, 26):
            for sh in (1.0, 0.5):
                variants[f"K={k}{', half' if sh < 1 else ''}"] = weekday_bias(m, t, p_, a_, k=k, shrink=sh)
        for vn, v in variants.items():
            e = ape(a_, v)
            tail = ""
            if vn != "none":
                _, dm, pv = dm_test(e[scored], base[scored])
                tail = f"   {dm:+6.2f} ({pv:.2g})"
            print(f"{name:<16}{vn:<18}{e.mean():>6.2f}%{e[dow == 6].mean():>7.2f}%{e[dow == 1].mean():>8.2f}%{tail}")


def _snapshot():
    def sha(name):
        return hashlib.sha256((REPO / "Dataset" / name).read_bytes()).hexdigest()[:12]

    import lightgbm
    import scipy
    import sklearn
    import statsmodels

    last = pd.read_csv(REPO / "Dataset/study1_daily.csv", usecols=["date"])["date"].max()
    print(
        f"Data: study1_daily.csv to {last} (sha256 {sha('study1_daily.csv')}), weather_daily {sha('weather_daily.csv')}, "
        f"weather_forecast_d1 {sha('weather_forecast_d1.csv')}"
    )
    print(
        f"Python {platform.python_version()}, lightgbm {lightgbm.__version__}, statsmodels {statsmodels.__version__}, "
        f"scikit-learn {sklearn.__version__}, scipy {scipy.__version__}, pandas {pd.__version__}, numpy {np.__version__}"
    )


def main():
    parts = {1, 2, 3, 4, 5, 6, 7, 8}
    if "--parts" in sys.argv:
        parts = {int(x) for x in sys.argv[sys.argv.index("--parts") + 1].split(",")}
    if 4 in parts:
        parts.add(3)
    if parts & {2, 6, 7, 8}:
        parts.add(1)
    _snapshot()
    daily, feat, base_cols, actual_wx, fc_wx, factors = load()
    with_actual = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx, vars_=MODEL_VARS)
    with_fc = weather_features(feat, made_wx=actual_wx, target_wx=fc_wx, vars_=MODEL_VARS)
    te = (feat["date"] >= "2024-01-01").values
    usable = (
        te & with_actual[MODEL_FEATURES].notna().all(axis=1).values & with_fc[MODEL_FEATURES].notna().all(axis=1).values
    )
    ctx = dict(
        daily=daily,
        feat=feat,
        factors=factors,
        usable=usable,
        today=feat[f"{TARGET}_today"].values,
        actual=feat[TARGET].values,
        tr=(feat["date"] <= "2022-12-31").values,
        va=((feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")).values,
        Xb=feat[base_cols],
        Xa=with_actual[base_cols + MODEL_FEATURES],
        Xf=with_fc[base_cols + MODEL_FEATURES],
        base_cols=base_cols,
    )
    for n, fn in [(1, part1), (2, part2), (3, part3), (4, part4), (5, part5), (6, part6), (7, part7), (8, part8)]:
        if n in parts:
            fn(ctx)


if __name__ == "__main__":
    main()
