"""Parts 6 to 8: robustness checks and weekday bias."""

import lightgbm as lgb
import numpy as np
import pandas as pd
from backtest import REPO, weekday_bias
from features import TARGET
from paper_common import LGB, ape, dm_test
from weather import WEATHER_FEATURES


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
