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

Usage:
    python ML/Study2/shape_audit.py     # about 2 minutes
"""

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
    return pd.DataFrame({
        "lead": k, "date": te.date, "y": te.y, "now": te.viol_now,
        "rule: distance": te.absdev.fillna(0), "rule: carried forward": te.r_shape.fillna(-1), "rule: slot history": te.r_slot.fillna(0),
        "v1 inputs": fit_predict(tr, te, cols, params, "y"),
        "+ shape": fit_predict(tr, te, cols + shape, params, "y"),
        "+ shape + history": fit_predict(tr, te, cols + shape + hist, params, "y"),
    })


def interval(g, a, b, n=300):
    rng = np.random.default_rng(0)
    days = list(g.groupby("date").indices.values())
    y, p, q = g.y.values, g[a].values, g[b].values
    s = []
    for _ in range(n):
        i = np.concatenate([days[j] for j in rng.integers(0, len(days), len(days))])
        s.append(ap(y[i], p[i]) - ap(y[i], q[i]))
    return "{:+.3f} to {:+.3f}".format(*np.percentile(s, [2.5, 97.5]))


def main():
    df = f.build_feature_table(load_study2()).sort_values("datetime").reset_index(drop=True)
    fq = df.set_index("datetime")["freq_hz"]
    ev = ((fq < f.FREQ_LOW) | (fq > f.FREQ_HIGH)).astype(float).where(fq.notna())
    out = pd.concat(Parallel(n_jobs=4)(delayed(job)(df, ev, k, q) for k in LEADS for q in QUARTERS))
    names = [c for c in out.columns if c not in ("lead", "date", "y", "now")]
    for k, g in out.groupby("lead"):
        g = g.reset_index(drop=True)
        print(f"\n{'ANY OF THE NEXT 4 SLOTS (live target)' if k == 0 else f'EXACTLY {15 * k} MINUTES AHEAD'}   {len(g):,} slots, rate {g.y.mean():.3f}")
        calm, rest = g[g.now == 0], g[~g.date.dt.month.isin([9, 10])]
        for c in names:
            qs = " ".join(f"{ap(z.y, z[c]):.2f}" for _, z in g.groupby(g.date.dt.quarter))
            print(f"  {c:<24}{ap(g.y, g[c]):.3f}   calm {ap(calm.y, calm[c]):.3f}   without Sep-Oct {ap(rest.y, rest[c]):.3f}   by quarter {qs}")
        full, rule = names[-1], max((c for c in names if c.startswith("rule")), key=lambda c: ap(g.y, g[c]))
        print(f"  full minus v1 inputs {interval(g, full, 'v1 inputs')};  minus the best rule ({rule[6:]}) {interval(g, full, rule)}")


if __name__ == "__main__":
    main()
