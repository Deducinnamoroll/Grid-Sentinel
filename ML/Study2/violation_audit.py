"""
violation_audit.py -- what would improve the frequency-violation classifier?

Run by hand (not in the daily workflow). Tests additions to the live
violation_lead model (ML/Study2/features.py FEATURE_COLS, ML/Study2/predict.py
settings) on three evaluation designs, all with Platt calibration on the
model's own last 45 days as live:

  fixed   train 2024-11-04 to 2025-06-30, validation 2025 H2, test 2026
          (the split in notebooks/03_violation_baseline.ipynb)
  walk    retrain at the start of each month of 2026 on everything before it
  daily   the live path: retrain for each day on everything before it, every
          5th day from 2026-07-01

Metrics: PR-AUC (average precision; the base rate is about 5%), ROC-AUC,
Brier score, and the hit rate of the 5% of slots ranked riskiest. "P(better)"
is the share of 300 day-block bootstrap resamples in which the addition's
PR-AUC beats the live model's. Results: Pipeline/docs/study2_violation_audit_notes.md.

The ramp-shock model (ramp_lead) gets the same treatment with --ramp (added
2026-12-23): its own candidate inputs, on the walk-forward and live designs.

Usage:
    python ML/Study2/violation_audit.py          # everything, about 30 minutes
    python ML/Study2/violation_audit.py --quick  # walk-forward tables only
    python ML/Study2/violation_audit.py --ramp   # the ramp-shock model, about 15 minutes
"""

import sys
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score as ap
from sklearn.metrics import brier_score_loss as brier
from sklearn.metrics import roc_auc_score as auc

warnings.filterwarnings("ignore")
REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "Pipeline"))
import features as f  # noqa: E402
from study2_io import load_study2  # noqa: E402

Y = "violation_lead"
LIVE = dict(n_estimators=500, learning_rate=0.05)
REG = dict(
    n_estimators=1000,
    learning_rate=0.03,
    num_leaves=15,
    min_child_samples=200,
    colsample_bytree=0.7,
    subsample=0.8,
    subsample_freq=1,
    reg_lambda=5,
)


def lead(event: pd.Series) -> np.ndarray:
    """Any event in the next 4 slots (by clock time, so gaps give NaN)."""
    return event.rolling("60min").max().shift(-4, freq="15min").reindex(event.index).values


def add_candidates(df: pd.DataFrame) -> pd.DataFrame:
    """Candidate features. Each uses only slots up to and including the slot
    the prediction is made in; the same-slot-on-earlier-days labels cover slots
    that ended at least 23 hours before."""
    s = df.set_index("datetime")
    fq = s["freq_hz"]
    v = ((fq < f.FREQ_LOW) | (fq > f.FREQ_HIGH)).astype(float).where(fq.notna())
    ob = ((fq < 49.9) | (fq > 50.05)).astype(float).where(fq.notna())

    def ago(x, delta):
        return x.reindex(s.index - delta).values

    out = df.copy()
    out["freq_now"] = fq.values
    out["absdev"] = (fq - 50).abs().values
    out["dist_band"] = np.minimum(fq - f.FREQ_LOW, f.FREQ_HIGH - fq).values
    out["minute"] = s.index.minute
    out["slot"] = s.index.hour * 4 + s.index.minute // 15
    out["viol_now"] = v.values
    out["viol_4"] = v.rolling("60min").sum().values
    out["viol_24h"] = v.rolling("1D").sum().values
    out["viol_7d"] = v.rolling("7D").mean().values
    out["ob_7d"] = ob.rolling("7D").mean().values
    out["ob_24h"] = ob.rolling("1D").mean().values
    vl = pd.Series(lead(v), index=s.index)
    for k in (1, 2, 7):
        out[f"viol_lead_d{k}"] = ago(vl, pd.Timedelta(days=k))
    out["same_slot_7d"] = np.nanmean([ago(v, pd.Timedelta(days=k)) for k in range(1, 8)], axis=0)
    out["freq_roll4_min"] = fq.rolling("60min").min().values
    out["freq_roll4_max"] = fq.rolling("60min").max().values
    for c in ("thermal_mw", "hydro_mw", "gas_mw", "net_trans_exchange_mw"):
        out[c.replace("_mw", "") + "_delta"] = (
            s[c] - pd.Series(ago(s[c], pd.Timedelta(minutes=15)), index=s.index)
        ).values
    out["gen_minus_demand"] = (s["total_gen_mw"] - s["demand_met_mw"]).values
    for side, cond in (("low", fq < f.FREQ_LOW), ("high", fq > f.FREQ_HIGH)):
        out[f"lead_{side}"] = lead(cond.astype(float).where(fq.notna()))
    out["ob_lead"] = lead(ob)
    known = out[Y].notna()
    out.loc[known, ["lead_low", "lead_high"]] = out.loc[known, ["lead_low", "lead_high"]].fillna(0)
    return out


BASE = list(f.FEATURE_COLS)
GROUPS = {
    "current frequency": ["freq_now", "absdev", "dist_band"],
    "clock (slot in hour)": ["minute", "slot"],
    "recent violations": ["viol_now", "viol_4", "viol_24h"],
    "regime (7-day rates)": ["viol_7d", "ob_7d", "ob_24h"],
    "same slot past days": ["viol_lead_d1", "viol_lead_d2", "viol_lead_d7", "same_slot_7d"],
    "1-hour freq range": ["freq_roll4_min", "freq_roll4_max"],
    "generation deltas": ["thermal_delta", "hydro_delta", "gas_delta", "net_trans_exchange_delta", "gen_minus_demand"],
}
ALL = BASE + sum(GROUPS.values(), [])
PICK = (
    BASE
    + GROUPS["current frequency"]
    + GROUPS["same slot past days"]
    + GROUPS["1-hour freq range"]
    + GROUPS["recent violations"]
)


def fit(tr, va, cols, params, target):
    m = lgb.LGBMClassifier(random_state=42, verbosity=-1, deterministic=True, force_row_wise=True, **params)
    m.fit(
        tr[cols],
        tr[target],
        eval_set=[(va[cols], va[target])],
        eval_metric="average_precision",
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    return m, f.fit_platt(m.predict_proba(va[cols])[:, 1], va[target])


def fixed(d, cols, params=LIVE, target=Y):
    tr = d[(d.date >= "2024-11-04") & (d.date <= "2025-06-30")]
    va = d[(d.date >= "2025-07-01") & (d.date <= "2025-12-31")]
    te = d[d.date >= "2026-01-01"]
    m, cal = fit(tr, va, cols, params, target)
    return cal(m.predict_proba(te[cols])[:, 1])


def walk(d, cols, params=LIVE, target=Y):
    ps, iters = [], []
    for mo in pd.period_range("2026-01", "2026-12", freq="M"):
        hist = d[d.date < mo.start_time]
        cut = hist.date.max() - pd.Timedelta(days=45)
        te = d[(d.date >= mo.start_time) & (d.date <= mo.end_time)]
        m, cal = fit(hist[hist.date <= cut], hist[hist.date > cut], cols, params, target)
        ps.append(cal(m.predict_proba(te[cols])[:, 1]))
        iters.append(m.best_iteration_)
    return np.concatenate(ps), iters


def top5(y, p):
    return y[np.argsort(-p)[: int(len(p) * 0.05)]].mean()


def p_better(y, p1, p0, dates, n=300):
    rng = np.random.default_rng(0)
    days = np.unique(dates)
    idx = {dd: np.where(dates == dd)[0] for dd in days}
    wins = 0
    for _ in range(n):
        sel = np.concatenate([idx[dd] for dd in rng.choice(days, len(days))])
        wins += ap(y[sel], p1[sel]) > ap(y[sel], p0[sel])
    return wins / n


def row(name, y, p, extra=""):
    print(f"  {name:<40}{ap(y, p):>7.3f}{auc(y, p):>7.3f}{brier(y, p):>8.4f}{top5(y, p):>8.3f}  {extra}")


def add_ramp_candidates(df: pd.DataFrame) -> pd.DataFrame:
    """Candidate inputs for the ramp-shock model, same rules as
    add_candidates: only slots up to the prediction slot, by clock time."""
    s = df.set_index("datetime")
    dd = s["demand_delta_mw"]
    rp = (dd.abs() > f.RAMP_THRESHOLD_MW).astype(float).where(dd.notna())

    def ago(x, delta):
        return x.reindex(s.index - delta).values

    out = df.copy()
    out["minute"] = s.index.minute
    out["slot"] = s.index.hour * 4 + s.index.minute // 15
    out["demand_now"] = s["demand_met_mw"].values
    out["ramp_now"] = rp.values
    out["ramps_24h"] = rp.rolling("1D").sum().values
    rl = pd.Series(lead(rp), index=s.index)
    for k in (1, 2, 7):
        out[f"ramp_lead_d{k}"] = ago(rl, pd.Timedelta(days=k))
    out["ramp_same_slot_7d"] = np.nanmean([ago(rl, pd.Timedelta(days=k)) for k in range(1, 8)], axis=0)
    # yesterday's demand change in each of the next four slots, and the largest
    for j in range(1, 5):
        out[f"delta_yday_next{j}"] = ago(dd, pd.Timedelta(days=1) - pd.Timedelta(minutes=15 * j))
    out["delta_yday_next_max"] = np.nanmax(np.abs(out[[f"delta_yday_next{j}" for j in range(1, 5)]].values), axis=1)
    return out


RAMP_GROUPS = {
    "clock (slot in hour)": ["minute", "slot"],
    "current demand and ramps": ["demand_now", "ramp_now", "ramps_24h"],
    "same slot past days": ["ramp_lead_d1", "ramp_lead_d2", "ramp_lead_d7", "ramp_same_slot_7d"],
    "yesterday's next-hour changes": [f"delta_yday_next{j}" for j in range(1, 5)] + ["delta_yday_next_max"],
}


def ramp_main():
    R = "ramp_lead"
    df = f.build_feature_table(load_study2()).sort_values("datetime").reset_index(drop=True)
    d = add_ramp_candidates(df).dropna(subset=[R]).reset_index(drop=True)
    te = d[d.date >= "2026-01-01"]
    y, dates = te[R].values, te.date.values
    head = f"  {'':<40}{'PR-AUC':>7}{'ROC':>7}{'Brier':>8}{'top 5%':>8}  P(better)"
    p0, it0 = walk(d, BASE, LIVE, R)
    print(f"\nRAMP SHOCK  [walk]  test 2026, {len(y)} slots, base rate {y.mean():.3f}")
    print(head)
    row("live model", y, p0, f"(best iterations by month {it0})")
    row("no model: same slot, last 7 days", y, te.ramp_same_slot_7d.fillna(0).values)
    for g, cols in RAMP_GROUPS.items():
        p1, _ = walk(d, BASE + cols, LIVE, R)
        row("+ " + g, y, p1, f"{p_better(y, p1, p0, dates):.2f}")
    allc = BASE + sum(RAMP_GROUPS.values(), [])
    best, best_ap, best_cols, best_prm = None, -1, None, None
    for name, cols, prm in (
        ("all additions", allc, LIVE),
        ("live inputs, regularised", BASE, REG),
        ("all additions, regularised", allc, REG),
    ):
        p1, it = walk(d, cols, prm, R)
        row(name, y, p1, f"{p_better(y, p1, p0, dates):.2f}  iterations {min(it)} to {max(it)}")
        if ap(y, p1) > best_ap:
            best, best_ap, best_cols, best_prm, best_name = p1, ap(y, p1), cols, prm, name
    mo = pd.to_datetime(dates).to_period("M")
    print(f"\n  by month, live against {best_name}:")
    for m in sorted(set(mo)):
        k = mo == m
        print(f"  {m}  rate {y[k].mean():.3f}   live {ap(y[k], p0[k]):.3f}   new {ap(y[k], best[k]):.3f}")
    days = sorted(d[d.date >= "2026-07-01"].date.unique())[::5]
    ys, a, b = [], [], []
    for day in days:
        hist = d[d.date < day]
        cut = hist.date.max() - pd.Timedelta(days=45)
        t = d[d.date == day]
        for cols, prm, acc in ((BASE, LIVE, a), (best_cols, best_prm, b)):
            m, cal = fit(hist[hist.date <= cut], hist[hist.date > cut], cols, prm, R)
            acc.append(cal(m.predict_proba(t[cols])[:, 1]))
        ys.append(t[R].values)
    ys, a, b = map(np.concatenate, (ys, a, b))
    print(
        f"\n  live path, {len(days)} days, base rate {ys.mean():.3f}: live PR-AUC {ap(ys, a):.3f} Brier {brier(ys, a):.4f}; "
        f"{best_name} PR-AUC {ap(ys, b):.3f} Brier {brier(ys, b):.4f}"
    )


def main():
    if "--ramp" in sys.argv:
        return ramp_main()
    quick = "--quick" in sys.argv
    df = f.build_feature_table(load_study2()).sort_values("datetime").reset_index(drop=True)
    d = add_candidates(df).dropna(subset=[Y]).reset_index(drop=True)
    te = d[d.date >= "2026-01-01"]
    y, dates = te[Y].values, te.date.values
    head = f"  {'':<40}{'PR-AUC':>7}{'ROC':>7}{'Brier':>8}{'top 5%':>8}  P(better)"

    designs = [("walk", walk)] if quick else [("fixed", fixed), ("walk", walk)]
    for name, fn in designs:
        out = fn(d, BASE)
        p0 = out[0] if name == "walk" else out
        print(f"\n1. ONE GROUP AT A TIME  [{name}]  test 2026, {len(y)} slots, base rate {y.mean():.3f}")
        print(head)
        row("live model", y, p0, f"(best iterations by month {out[1]})" if name == "walk" else "")
        row("no model: |frequency - 50| now", y, te.absdev.fillna(0).values)
        row("no model: same slot, last 7 days", y, te.same_slot_7d.fillna(0).values)
        for g, cols in GROUPS.items():
            out1 = fn(d, BASE + cols)
            p1 = out1[0] if name == "walk" else out1
            row("+ " + g, y, p1, f"{p_better(y, p1, p0, dates):.2f}")
        out1 = fn(d, ALL)
        row("+ all of the above", y, out1[0] if name == "walk" else out1)

    p0, _ = walk(d, BASE)
    print("\n2. COMBINATIONS AND SETTINGS  [walk]")
    print(head)
    best = None
    for name, cols, prm in (
        ("picked four groups", PICK, LIVE),
        ("live features, regularised", BASE, REG),
        ("all additions, regularised", ALL, REG),
        ("picked four, regularised", PICK, REG),
    ):
        p1, it = walk(d, cols, prm)
        row(name, y, p1, f"{p_better(y, p1, p0, dates):.2f}  iterations {min(it)} to {max(it)}")
        if name == "picked four, regularised":
            best = p1
    pl, _ = walk(d, PICK, REG, "lead_low")
    ph, _ = walk(d, PICK, REG, "lead_high")
    pc = 1 - (1 - pl) * (1 - ph)
    row("picked four, reg., low and high apart", y, pc, f"{p_better(y, pc, p0, dates):.2f}")
    if quick:
        return

    dd = d.dropna(subset=["ob_lead"])
    yo = dd[dd.date >= "2026-01-01"]["ob_lead"].values
    for name, cols in (("live features", BASE), ("picked four", PICK)):
        po, _ = walk(dd, cols, REG, "ob_lead")
        print(
            f"  49.9-50.05 Hz target, {name:<14} base rate {yo.mean():.3f}  PR-AUC {ap(yo, po):.3f}  ROC {auc(yo, po):.3f}"
        )

    print("\n3. BY MONTH  [walk]  PR-AUC, live against picked four, regularised")
    mo = pd.to_datetime(dates).to_period("M")
    for m in sorted(set(mo)):
        k = mo == m
        print(f"  {m}  rate {y[k].mean():.3f}   live {ap(y[k], p0[k]):.3f}   new {ap(y[k], best[k]):.3f}")

    print("\n4. LIVE PATH  retrain for each day, every 5th day from 2026-07-01")
    days = sorted(d[d.date >= "2026-07-01"].date.unique())[::5]
    ys, a, b = [], [], []
    for day in days:
        hist = d[d.date < day]
        cut = hist.date.max() - pd.Timedelta(days=45)
        t = d[d.date == day]
        for cols, prm, acc in ((BASE, LIVE, a), (PICK, REG, b)):
            m, cal = fit(hist[hist.date <= cut], hist[hist.date > cut], cols, prm, Y)
            acc.append(cal(m.predict_proba(t[cols])[:, 1]))
        ys.append(t[Y].values)
    ys, a, b = map(np.concatenate, (ys, a, b))
    print(
        f"  {len(days)} days, base rate {ys.mean():.3f}: live PR-AUC {ap(ys, a):.3f} Brier {brier(ys, a):.4f}; "
        f"new PR-AUC {ap(ys, b):.3f} Brier {brier(ys, b):.4f}"
    )

    tr = d[d.date <= "2026-11-07"]
    m, _ = fit(tr, d[(d.date > "2026-11-07")], PICK, REG, Y)
    imp = pd.Series(m.booster_.feature_importance("gain"), index=PICK)
    print("\n5. NEW MODEL, SHARE OF GAIN (trained to 2026-11-07)")
    print((imp / imp.sum()).sort_values(ascending=False).head(10).round(3).to_string())


if __name__ == "__main__":
    main()
