"""
shape_audit.py -- does knowing the shape of the hour improve the violation
model? (added 2026-12-23). Changes nothing; prints only.

hour_boundary.py found that India's frequency jumps on the hour. The live
violation model had the hour but not the minute, so it could not see that. This
adds, for each of the next slots (features.add_shape_features):

    shape    the slot's mean frequency over the last 28 days, the share of
             those days it was above 50.1 or below 49.85 Hz, the current
             frequency carried forward by the usual change between the two
             slots, and the minute of the hour
    history  the share of the last 7 and 28 days that slot was in violation

Only days before the predicted slot's own day are averaged, so no value from
that slot or later is used. Retrained each quarter of 2026 on everything
before it, as in lead_time_audit.py, against the risk-v1 inputs and three rules
that need no model: distance from 50 Hz now; the carried-forward frequency's
distance past the limits; and the slot's 28-day violation share.

Scored as PR-AUC with 95% intervals from resampling whole days, on the live
target (any of the next 4 slots) and on naming one exact slot.

--checks repeats the live target with other frequency limits (narrower, India's
49.90 to 50.05 Hz operating band, low side only, high side only) and other seeds,
and the ramp-shock model against its rule with other ramp sizes.

Usage:
    python ML/Study2/shape_audit.py           # about 2 minutes
    python ML/Study2/shape_audit.py --checks  # about 90 seconds
"""

import sys
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from lead_time_audit import QUARTERS, ap, at_lead, f, fit_predict, load_study2

warnings.filterwarnings("ignore")
LEADS = (0, 1, 2, 4, 8)  # 0 = the live target
SLOTS = range(1, 5)


def job(df, ev, k, q):
    cols, params = f.VIOLATION_V1_COLS, f.VIOLATION_PARAMS
    shape, hist = f.SHAPE_COLS, f.HISTORY_COLS
    ks = [k] if k else list(SLOTS)
    d = df.copy()
    d["y"] = np.fmax.reduce([at_lead(ev, j) for j in ks])
    past = np.stack([np.maximum(d[f"carried{j}"] - f.FREQ_HIGH, f.FREQ_LOW - d[f"carried{j}"]) for j in ks])
    d["r_shape"], d["r_slot"] = np.fmax.reduce(past), np.fmax.reduce([d[f"hist28_{j}"].values for j in ks])
    d = d.dropna(subset=["y"])
    te = d[(d.date >= q.start_time) & (d.date <= q.end_time)]
    tr = d[d.date < q.start_time - pd.Timedelta(days=1)]
    params = {**params, "n_jobs": 2}
    return pd.DataFrame(
        {
            "lead": k,
            "date": te.date,
            "y": te.y,
            "now": te.viol_now,
            "rule: distance": te.absdev.fillna(0),
            "rule: carried forward": te.r_shape.fillna(-1),
            "rule: slot history": te.r_slot.fillna(0),
            "v1 inputs": fit_predict(tr, te, cols, params, "y"),
            "+ shape": fit_predict(tr, te, cols + shape, params, "y"),
            "+ shape + history": fit_predict(tr, te, cols + shape + hist, params, "y"),
        }
    )


def interval(g, a, b, n=300):
    rng = np.random.default_rng(0)
    days = list(g.groupby("date").indices.values())
    y, p, q = g.y.values, g[a].values, g[b].values
    s = []
    for _ in range(n):
        i = np.concatenate([days[j] for j in rng.integers(0, len(days), len(days))])
        s.append(ap(y[i], p[i]) - ap(y[i], q[i]))
    return "{:+.3f} to {:+.3f}".format(*np.percentile(s, [2.5, 97.5]))


def check_job(d, q, seed, tag):
    te = d[(d.date >= q.start_time) & (d.date <= q.end_time)]
    tr = d[d.date < q.start_time - pd.Timedelta(days=1)]
    p = {**f.VIOLATION_PARAMS, "n_jobs": 2}
    return pd.DataFrame(
        {
            "case": tag,
            "date": te.date,
            "y": te.y,
            "carried": te.r_shape.fillna(-1),
            "v1": fit_predict(tr, te, f.VIOLATION_V1_COLS, p, "y", seed),
            "v2": fit_predict(tr, te, f.VIOLATION_FEATURE_COLS, p, "y", seed),
        }
    )


def checks():
    raw, resid = load_study2(), f.build_study1_residual_signal()
    low, high, jobs = f.FREQ_LOW, f.FREQ_HIGH, []
    for lo, hi, seeds in (
        (low, high, (42, 1, 2)),
        (49.8, 50.15, (42,)),
        (49.9, 50.05, (42,)),
        (low, 99, (42,)),
        (0, high, (42,)),
    ):
        f.FREQ_LOW, f.FREQ_HIGH = lo, hi  # the labels and inputs both follow the limits
        d = f.build_feature_table(raw, study1_residual=resid)
        d["y"] = d["violation_lead"]
        d["r_shape"] = np.fmax.reduce([np.maximum(d[f"carried{j}"] - hi, lo - d[f"carried{j}"]) for j in SLOTS])
        d = d.dropna(subset=["y"])[["date", "y", "r_shape"] + f.VIOLATION_FEATURE_COLS]
        name = f"above {hi}" if lo == 0 else f"below {lo}" if hi == 99 else f"outside {lo} to {hi}"
        jobs += [delayed(check_job)(d, q, s, f"{name}, seed {s}") for s in seeds for q in QUARTERS]
    f.FREQ_LOW, f.FREQ_HIGH = low, high
    out = pd.concat(Parallel(n_jobs=4)(jobs))
    print(
        f"{'any of the next 4 slots':<34}{'rate':>6}{'rule':>7}{'v1':>7}{'v2':>7}   v2 - v1 (95%)        v2 - rule (95%)"
    )
    for case, g in out.groupby("case", sort=False):
        g = g.reset_index(drop=True)
        print(
            f"{case:<34}{g.y.mean():>6.3f}{ap(g.y, g.carried):>7.3f}{ap(g.y, g.v1):>7.3f}{ap(g.y, g.v2):>7.3f}   "
            f"{interval(g, 'v2', 'v1')}   {interval(g, 'v2', 'carried')}"
        )


def ramp_job(d, q, tag):
    cols, params = f.model_spec("ramp_lead")
    te = d[(d.date >= q.start_time) & (d.date <= q.end_time)]
    tr = d[d.date < q.start_time - pd.Timedelta(days=1)]
    return pd.DataFrame(
        {
            "case": tag,
            "date": te.date,
            "y": te.y,
            "rule": te.ramp_same_slot_7d.fillna(0),
            "model": fit_predict(tr, te, cols, {**params, "n_jobs": 2}, "y"),
        }
    )


def ramp_checks():
    raw, resid, size, jobs = load_study2(), f.build_study1_residual_signal(), f.RAMP_THRESHOLD_MW, []
    for share in (0.6, 0.8, 1, 1.2, 1.4):
        f.RAMP_THRESHOLD_MW = size * share
        d = f.build_feature_table(raw, study1_residual=resid).rename(columns={"ramp_lead": "y"}).dropna(subset=["y"])
        jobs += [
            delayed(ramp_job)(d[["date", "y"] + f.RAMP_FEATURE_COLS], q, f"ramp over {size * share:,.0f} MW")
            for q in QUARTERS
        ]
    f.RAMP_THRESHOLD_MW = size
    out = pd.concat(Parallel(n_jobs=4)(jobs))
    print(f"\n{'any of the next 4 slots':<34}{'rate':>6}{'rule':>7}{'model':>7}   model - rule (95%)")
    for case, g in out.groupby("case", sort=False):
        g = g.reset_index(drop=True)
        print(
            f"{case:<34}{g.y.mean():>6.3f}{ap(g.y, g.rule):>7.3f}{ap(g.y, g.model):>7.3f}   {interval(g, 'model', 'rule')}"
        )


def main():
    df = f.build_feature_table(load_study2()).sort_values("datetime").reset_index(drop=True)
    fq = df.set_index("datetime")["freq_hz"]
    ev = ((fq < f.FREQ_LOW) | (fq > f.FREQ_HIGH)).astype(float).where(fq.notna())
    out = pd.concat(Parallel(n_jobs=4)(delayed(job)(df, ev, k, q) for k in LEADS for q in QUARTERS))
    names = [c for c in out.columns if c not in ("lead", "date", "y", "now")]
    for k, g in out.groupby("lead"):
        g = g.reset_index(drop=True)
        print(
            f"\n{'ANY OF THE NEXT 4 SLOTS (live target)' if k == 0 else f'EXACTLY {15 * k} MINUTES AHEAD'}   {len(g):,} slots, rate {g.y.mean():.3f}"
        )
        calm, rest = g[g.now == 0], g[~g.date.dt.month.isin([9, 10])]
        for c in names:
            qs = " ".join(f"{ap(z.y, z[c]):.2f}" for _, z in g.groupby(g.date.dt.quarter))
            print(
                f"  {c:<24}{ap(g.y, g[c]):.3f}   calm {ap(calm.y, calm[c]):.3f}   without Sep-Oct {ap(rest.y, rest[c]):.3f}   by quarter {qs}"
            )
        full, rule = names[-1], max((c for c in names if c.startswith("rule")), key=lambda c: ap(g.y, g[c]))
        print(
            f"  full minus v1 inputs {interval(g, full, 'v1 inputs')};  minus the best rule ({rule[6:]}) {interval(g, full, rule)}"
        )


if __name__ == "__main__":
    if "--checks" in sys.argv:
        checks()
        ramp_checks()
    else:
        main()
