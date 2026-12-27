"""Settings, error measures and significance tests shared by the paper's evaluation."""

import numpy as np
from backtest import HORIZON, LEVEL
from scipy import stats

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


def holm_bh(p):
    """Holm and Benjamini-Hochberg adjusted p-values."""
    p = np.asarray(p, dtype=float)
    n, o = len(p), np.argsort(p)
    holm = np.empty(n)
    holm[o] = np.minimum(1, np.maximum.accumulate((n - np.arange(n)) * p[o]))
    bh = np.empty(n)
    bh[o] = np.minimum(1, np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1])
    return holm, bh
