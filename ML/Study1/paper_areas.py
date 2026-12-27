"""Parts 4 and 5: rolling ranges and the area forecasts."""

import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from backtest import LEVEL, REPO
from paper_common import ALPHA, LGB, SEASONS, dm_test, holm_bh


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
