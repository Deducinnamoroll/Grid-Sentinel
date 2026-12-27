"""
lead_time_audit.py -- how does warning skill fall with lead time, and does
the model beat the simple rule in every season?

For each risk model (violation, ramp shock) and each lead time k = 1..8
slots (15 minutes to 2 hours), the target is the event in slot t+k exactly
(not "any of the next four", as live), so each k is one warning time. The
live model's inputs and settings (features.model_spec) are retrained at the
start of each quarter of 2026 on everything before it (last 45 days for
early stopping, Platt calibration), and compared with the no-model rule:

  violation  |frequency - 50 Hz| in slot t
  ramp       share of the previous 7 days with a ramp in the same clock slot as t+k

The ramp model's history inputs cover only the next hour, while the rule always
looks at the target slot, so beyond 60 minutes the plain comparison is unfair to
the model. "model + slot" repeats it with the rule's own number as an input.

LIVE TARGET: the logged live-path probabilities (Dataset/predictions/study2_risk.csv,
event in any of the next four slots) against the same rules, on all slots and on
"calm" slots only, where the event is not already happening in slot t: a
prediction made during an excursion is persistence, not a warning.

Scores are PR-AUC (average precision) with a 95% day-block bootstrap interval
for model minus rule, by lead time and by quarter. Run by hand:
    python ML/Study2/lead_time_audit.py         (under 10 minutes)
    python ML/Study2/lead_time_audit.py --live  (the live-target part only)
Results: Pipeline/docs/study2_lead_time_notes.md
"""

import sys
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score as ap

warnings.filterwarnings("ignore")
REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "Pipeline"))
import features as f  # noqa: E402
from study2_io import load_study2  # noqa: E402

LEADS = range(1, 9)
QUARTERS = pd.period_range("2026Q1", "2026Q4", freq="Q")


def at_lead(event: pd.Series, k: int) -> np.ndarray:
    """The event in slot t+k, by clock time (NaN if that slot is missing)."""
    return event.reindex(event.index + pd.Timedelta(minutes=15 * k)).values


def fit_predict(hist, test, cols, params, y, seed=42):
    cut = hist.date.max() - pd.Timedelta(days=45)
    tr, va = hist[hist.date <= cut], hist[hist.date > cut]
    m = lgb.LGBMClassifier(random_state=seed, verbosity=-1, deterministic=True, force_row_wise=True, **params)
    m.fit(
        tr[cols],
        tr[y],
        eval_set=[(va[cols], va[y])],
        eval_metric="average_precision",
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    cal = f.fit_platt(m.predict_proba(va[cols])[:, 1], va[y])
    return cal(m.predict_proba(test[cols])[:, 1])


def boot(y, p1, p0, dates, n=300):
    rng = np.random.default_rng(0)
    days = np.unique(dates)
    idx = {d: np.where(dates == d)[0] for d in days}
    diffs = []
    for _ in range(n):
        sel = np.concatenate([idx[d] for d in rng.choice(days, len(days))])
        diffs.append(ap(y[sel], p1[sel]) - ap(y[sel], p0[sel]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return lo, hi


def live_target(df, events):
    log = pd.read_csv(REPO / "Dataset/predictions/study2_risk.csv", parse_dates=["date"])
    x = df[["date", "time", "datetime", "absdev", "ramp_same_slot_7d"]].copy()
    for name, ev in events.items():
        x[f"{name}_now"] = ev.values
    log = log.merge(x, on=["date", "time"], how="inner")
    print(f"\nLIVE TARGET  event in any of the next 4 slots, logged {log.date.min().date()} to {log.date.max().date()}")
    print(f"  {'':<26}{'n':>7} {'rate':>6} {'model':>7} {'rule':>7}   model - rule (95% CI)")
    for name, rule in (("violation", "absdev"), ("ramp", "ramp_same_slot_7d")):
        d = log.dropna(subset=[f"actual_{name}", f"{name}_prob", f"{name}_now"])
        for label, g in (("all slots", d), ("calm slots only", d[d[f"{name}_now"] == 0])):
            y, p, q = g[f"actual_{name}"].values, g[f"{name}_prob"].values, g[rule].fillna(0).values
            lo, hi = boot(y, p, q, g.date.values)
            print(
                f"  {name + ', ' + label:<26}{len(g):>7} {y.mean():>6.3f} {ap(y, p):>7.3f} {ap(y, q):>7.3f}   "
                f"{ap(y, p) - ap(y, q):+.3f} ({lo:+.3f} to {hi:+.3f})"
            )


def main():
    df = f.build_feature_table(load_study2()).sort_values("datetime").reset_index(drop=True)
    s = df.set_index("datetime")
    fq, dd = s["freq_hz"], s["demand_delta_mw"]
    events = {
        "violation": ((fq < f.FREQ_LOW) | (fq > f.FREQ_HIGH)).astype(float).where(fq.notna()),
        "ramp": (dd.abs() > f.RAMP_THRESHOLD_MW).astype(float).where(dd.notna()),
    }
    live_target(df, events)
    if "--live" in sys.argv:
        return
    out = []
    for name, ev, own in [
        ("violation", events["violation"], False),
        ("ramp", events["ramp"], False),
        ("ramp", events["ramp"], True),
    ]:
        cols, params = f.model_spec("violation_lead" if name == "violation" else "ramp_lead")
        if name == "violation":
            cols = f.VIOLATION_V1_COLS  # the inputs these results describe; shape_audit.py has the later ones
        if own:
            cols = cols + ["rule"]
        print(f"\n{name.upper()}{' + SLOT' if own else ''}  event in slot t+k; 2026, quarterly retrain")
        print(f"  {'lead':>7} {'rate':>6} {'model':>7} {'rule':>7}   model - rule (95% CI)")
        for k in LEADS:
            d = df.copy()
            d["y"] = at_lead(ev, k)
            if name == "violation":
                d["rule"] = d["absdev"]
            else:
                d["rule"] = np.nanmean(
                    [
                        ev.reindex(s.index + pd.Timedelta(minutes=15 * k) - pd.Timedelta(days=j)).values
                        for j in range(1, 8)
                    ],
                    axis=0,
                )
            d = d.dropna(subset=["y"])
            ps, ys, rs, ds, qs = [], [], [], [], []
            for q in QUARTERS:
                te = d[(d.date >= q.start_time) & (d.date <= q.end_time)]
                hist = d[d.date < q.start_time - pd.Timedelta(days=1)]  # t+k may reach into the next day
                if te.empty:
                    continue
                ps.append(fit_predict(hist, te, cols, params, "y"))
                ys.append(te.y.values)
                rs.append(te.rule.fillna(0).values)
                ds.append(te.date.values)
                qs.append(np.full(len(te), str(q)))
            y, p, r, dt, qq = map(np.concatenate, (ys, ps, rs, ds, qs))
            lo, hi = boot(y, p, r, dt)
            print(
                f"  {15 * k:>4} min {y.mean():>6.3f} {ap(y, p):>7.3f} {ap(y, r):>7.3f}   {ap(y, p) - ap(y, r):+.3f} ({lo:+.3f} to {hi:+.3f})"
            )
            for q in np.unique(qq):
                m_ = qq == q
                out.append(
                    dict(
                        model=name + (" + slot" if own else ""),
                        lead=15 * k,
                        quarter=q,
                        rate=y[m_].mean(),
                        model_ap=ap(y[m_], p[m_]),
                        rule_ap=ap(y[m_], r[m_]),
                    )
                )
    t = pd.DataFrame(out)
    print("\nBY QUARTER  PR-AUC, model / rule, at 15, 30, 60 and 120 minutes")
    for name, g in t.groupby("model", sort=False):
        print(f"  {name}")
        for q, gq in g.groupby("quarter"):
            cells = "   ".join(
                f"{int(x.lead):>3} min {x.model_ap:.3f}/{x.rule_ap:.3f}"
                for x in gq.itertuples()
                if x.lead in (15, 30, 60, 120)
            )
            print(f"    {q} rate {gq.rate.mean():.3f}   {cells}")
        print(f"    model ahead of rule in {(g.model_ap > g.rule_ap).sum()} of {len(g)} quarter-and-lead cells")


if __name__ == "__main__":
    main()
