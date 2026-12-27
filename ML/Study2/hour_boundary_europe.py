"""
hour_boundary_europe.py -- is India's on-the-hour jump different from Europe's?
(added 2026-12-23)

Measures both grids the same way: one frequency reading every 15 minutes, on
the same calendar days, in local time (IST; German time for Europe), with the
jump and the :45 to :00 change defined in hour_boundary.py. Reads
europe_frequency_15min.csv (from fetch_europe_frequency.py) and
Dataset/study2_scada.csv, and changes nothing.

RULES, written before any European result was looked at:

  Method check  Europe moved its day-ahead trading from hourly to 15-minute
                blocks on 1 October 2025, and its hourly deviations are
                reported to have shrunk. The mean size of the hourly jump
                (sign ignored) must fall here too, with a 95% interval for
                after minus before below zero. If not, 15-minute readings
                cannot see the effect and nothing below should be used.
  Direction     An hour counts as up or down when its 95% interval excludes
                zero. "India is different" holds if, before the reform, Europe
                has at least 3 down hours on BOTH measures while India has
                none on the same days. It fails if Europe has none on either.
                Anything else is unclear.
  Persistence   Whether India's jump is larger than Europe's after the
                reform, when both trade in 15-minute blocks.

The Indian report calls its readings instantaneous but gives no detail, so everything is repeated with Europe's 1-minute and 15-minute means.
The rules are judged on instants; a verdict that flips is reported as such.

Corrected after the first run: the download covers whole UTC days, so 00:00 and
01:00 German time have no jump. The persistence test now compares India on the
same 22 hours. The rules are unchanged, and so is every verdict.

Usage:
    python ML/Study2/hour_boundary_europe.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hour_boundary import REPO, VALID, grid, on_hour  # noqa: E402

EUROPE = Path(__file__).resolve().parent / "europe_frequency_15min.csv"
REFORM = pd.Timestamp("2025-10-01")
KINDS = ["instant", "minute", "block_after", "block_before"]


def europe_grid(col):
    """Days as rows, the 96 local quarter-hours as columns, sampled days only."""
    d = pd.read_csv(EUROPE)
    t = pd.to_datetime(d["utc"], utc=True).dt.tz_convert("Europe/Berlin")
    w = grid(
        pd.DataFrame({"date": t.dt.tz_localize(None).dt.normalize(), "time": t.dt.strftime("%H:%M"), "f": d[col]}),
        "f",
        *VALID,
    )
    return w  # unsampled days are empty rows, so no jump is taken across them


def boot(a, stat, n=2000):
    """95% interval of stat(rows) when days (8 apart) are drawn with replacement."""
    rng = np.random.default_rng(0)
    return np.percentile([stat(a[rng.integers(0, len(a), len(a))]) for _ in range(n)], [2.5, 97.5], axis=0)


def hours(f):
    """Mean per hour, and which hours are clearly up and clearly down."""
    a = f.dropna(how="all").values
    lo, hi = boot(a, lambda x: np.nanmean(x, axis=0))
    return np.nanmean(a, axis=0), lo > 0, hi < 0, len(a)


def size(a):
    """Mean over the hours of the size of the average jump."""
    return np.nanmean(np.abs(np.nanmean(a, axis=0)))


def main():
    ind = grid(pd.read_csv(REPO / "Dataset/study2_scada.csv", parse_dates=["date"]), "freq_hz", *VALID)
    for kind in KINDS:
        eu = europe_grid(kind)
        days = eu.index[eu.notna().sum(axis=1) > 48]
        both = days.intersection(ind.index[ind.notna().sum(axis=1) > 48])
        e, i = on_hour(eu), on_hour(ind)
        print(f"\n=== Europe: {kind}   ({len(days)} days, {len(both)} also in India) ===")
        parts = {"before": both[both < REFORM], "after": both[both >= REFORM]}
        down = {}
        for p, dd in parts.items():
            for grid_name, g in (("Europe", e), ("India", i)):
                for m_name, f in (("jump", g[0]), (":45 to :00", g[1])):
                    m, up, dn, n = hours(f.loc[dd])
                    down[p, grid_name, m_name] = dn.sum()
                    print(
                        f"  {p:<7}{grid_name:<7}{m_name:<11} {n:>3} days  up {up.sum():>2}  down {dn.sum():>2}  mean size "
                        f"{np.nanmean(np.abs(m)):5.1f} mHz   " + " ".join(f"{x:+.0f}" for x in m)
                    )
        a, b = (e[0].loc[parts[p]].dropna(how="all").values for p in ("before", "after"))
        rng = np.random.default_rng(1)
        pick = lambda x: x[rng.integers(0, len(x), len(x))]
        ci = np.percentile([size(pick(b)) - size(pick(a)) for _ in range(2000)], [2.5, 97.5])
        c = i[0].loc[parts["after"]].dropna(how="all").values
        c = c[:, ~np.isnan(b).all(axis=0)]  # the hours Europe has
        ci2 = np.percentile([size(pick(c)) - size(pick(b)) for _ in range(2000)], [2.5, 97.5])
        ed = [down["before", "Europe", k] for k in ("jump", ":45 to :00")]
        nd = [down["before", "India", k] for k in ("jump", ":45 to :00")]
        verdict = "HOLDS" if min(ed) >= 3 and max(nd) == 0 else "FAILS" if max(ed) == 0 else "UNCLEAR"
        print(
            f"  Method check: Europe's jump size after minus before {size(b) - size(a):+.1f} [{ci[0]:+.1f}, {ci[1]:+.1f}] mHz -> "
            f"{'PASS' if ci[1] < 0 else 'FAIL'}"
        )
        print(
            f"  Direction, before the reform: Europe down at {ed[0]} and {ed[1]} hours, India at {nd[0]} and {nd[1]} -> {verdict}"
        )
        print(
            f"  Persistence, after the reform: India minus Europe {size(c) - size(b):+.1f} [{ci2[0]:+.1f}, {ci2[1]:+.1f}] mHz"
        )


if __name__ == "__main__":
    main()
