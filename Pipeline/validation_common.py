"""Baselines, result recording and the checks every dataset shares."""

import json
from pathlib import Path

import pandas as pd

# ── Paths ─────────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "Dataset"
KNOWN_GAPS_FILE = REPO_ROOT / "Pipeline" / "known_gaps.json"
NULL_BASELINE_FILE = REPO_ROOT / "Pipeline" / "null_baselines.json"

# A column's null% has to rise by more than this many percentage points above its
# stored baseline to get flagged -- small fluctuations are expected as more rows
# accumulate; this is tuned to catch a structural degradation (a field going from
# "sometimes null" to "usually null"), not single-row noise.
NULL_DRIFT_THRESHOLD_PP = 5.0

STUDY1_D = DATASET_DIR / "study1_daily.csv"
STUDY1_H = DATASET_DIR / "study1_hourly.csv"
STUDY2 = DATASET_DIR / "study2_scada.csv"
STUDY3 = DATASET_DIR / "study3_states.csv"

# ── Baseline thresholds ───────────────────────────────────────────────────────
BASELINE_ROWS = {
    "study1_daily": 2660,
    "study1_hourly": 46728,
    "study2_scada": 56796,  # 2026-07-07: full rebuild from all raw XLS files after discovering ~40% of legacy date labels were wrong (day/month transposed)
    "study3_states": 99000,  # 2026-07-10: first full build, ~2678 dates x ~37 states/UTs/entities
}

BASELINE_COLS = {
    "study1_daily": 144,
    "study1_hourly": 151,
    "study2_scada": 166,  # storage_demand_mw, storage_gen_mw added 2026-11-20; wide frame (slim file + study1_daily join), not the committed file
    "study3_states": 11,  # max_ace_mw added 2026-11-19
}

REGIONS = ["NR", "WR", "SR", "ER", "NER"]

# Maximum days a dataset's latest date is allowed to lag behind today
# before a warning is raised. Accounts for weekends and the 1-day
# publication lag in NLDC reports.
MAX_LAG_DAYS = 5

# ── Inter-regional corridors checked for net = import - export ───────────────
IR_CORRIDORS = [
    "ir_er_nr",
    "ir_er_wr",
    "ir_er_sr",
    "ir_er_ner",
    "ir_ner_nr",
    "ir_wr_nr",
    "ir_wr_sr",
]

# ── Cross-border countries ────────────────────────────────────────────────────
XB_COUNTRIES = ["bhutan", "nepal", "bangladesh", "myanmar"]

# ── Result tracking ───────────────────────────────────────────────────────────
_results: list[tuple[str, str, str]] = []  # (status, dataset, message)


def _record(status: str, dataset: str, message: str) -> None:
    _results.append((status, dataset, message))
    tag = f"[{status:4s}]"
    print(f"  {tag}  {dataset}: {message}")


def ok(dataset: str, message: str) -> None:
    _record("PASS", dataset, message)


def warn(dataset: str, message: str) -> None:
    _record("WARN", dataset, message)


def fail(dataset: str, message: str) -> None:
    _record("FAIL", dataset, message)


# ── Loaders ───────────────────────────────────────────────────────────────────


def _load(path: Path, label: str) -> pd.DataFrame | None:
    if not path.exists():
        fail(label, f"file not found: {path}")
        return None
    df = pd.read_csv(path, low_memory=False)
    return df


def _load_known_gaps() -> dict:
    if not KNOWN_GAPS_FILE.exists():
        return {}
    with open(KNOWN_GAPS_FILE, encoding="utf-8") as fh:
        data = json.load(fh)
    return {dataset: {entry["date"] for entry in entries} for dataset, entries in data.get("gaps", {}).items()}


_KNOWN_GAPS = _load_known_gaps()


def _load_null_baselines() -> dict:
    if not NULL_BASELINE_FILE.exists():
        return {}
    with open(NULL_BASELINE_FILE, encoding="utf-8") as fh:
        return json.load(fh).get("null_pct_baseline", {})


_NULL_BASELINES = _load_null_baselines()


def _check_null_drift(df: pd.DataFrame, label: str) -> None:
    """Flags a column whose null% has risen meaningfully above its stored baseline
    -- catches a source format change silently degrading one field (e.g. a section
    header the parser matches on shifting position) without needing every column to
    be non-null, which most legitimately aren't (see null_baselines.json's _meta)."""
    baseline = _NULL_BASELINES.get(label)
    if not baseline:
        return
    current = (df.isna().mean() * 100).round(2)
    drifted = []
    for col, base_pct in baseline.items():
        if col not in current.index:
            continue
        delta = current[col] - base_pct
        if delta > NULL_DRIFT_THRESHOLD_PP:
            drifted.append(f"{col} ({base_pct}% -> {current[col]}%)")
    if drifted:
        warn(label, f"{len(drifted)} column(s) with null% risen >{NULL_DRIFT_THRESHOLD_PP}pp above baseline: {drifted}")
    else:
        ok(label, "no column null% drifted above baseline")


def _check_date_gaps(df: pd.DataFrame, label: str, date_col: str = "date") -> None:
    """Compares the dataset's actual missing dates (within its own min-max range)
    against Pipeline/known_gaps.json. A gap not in that file is either a genuine new
    problem (scraper regression, parser bug) or a real new NLDC-side absence that
    just hasn't been individually verified and added yet -- either way, it shouldn't
    pass silently. See known_gaps.json's `_meta` block for how to regenerate it.
    """
    if date_col not in df.columns or not KNOWN_GAPS_FILE.exists():
        return
    dates = pd.to_datetime(df[date_col]).dt.date
    present = set(dates)
    full_range = pd.date_range(dates.min(), dates.max(), freq="D")
    missing = {d.date().isoformat() for d in full_range if d.date() not in present}
    known = _KNOWN_GAPS.get(label, set())
    unexplained = sorted(missing - known)
    if unexplained:
        fail(label, f"{len(unexplained)} date gap(s) not in known_gaps.json (new/unexplained): {unexplained}")
    else:
        ok(label, f"all {len(missing)} date gap(s) accounted for in known_gaps.json")


# Generation-mix and frequency sanity. Both bounds mirror the parsers'
# _reconcile_daily() (Scrapings/parse_psp_*.py: SHARE_TOL_PP, FVI_MAX), which fix
# these source-side errors at parse time, so a FAIL here means a new source quirk
# the parser didn't catch or a row written around the parser.
SHARE_TOL_PP = 1.0  # printed share vs. share recomputed from the gen table
FVI_MAX = 5.0  # FVI is a small index; every real day 2018-2026 is < 0.43
FVI_WARN = 1.0  # above this is possible but unusual -- worth eyeballing


def _check_gen_share_and_fvi(df: pd.DataFrame, label: str) -> None:
    """share_res_pct / share_nonfossil_pct must agree with the gen_* columns, and
    freq_fvi must be a plausible index value (49.215 on 2021-03-02 was a Hz value
    printed in the FVI cell). Rows broadcast to hourly/15-min grain are reported
    by date."""
    gen = ["gen_res_mu", "gen_total_mu", "gen_hydro_mu", "gen_nuclear_mu"]
    if all(c in df.columns for c in gen):
        total = df["gen_total_mu"].where(df["gen_total_mu"] > 0)
        targets = {
            "share_res_pct": df["gen_res_mu"] / total * 100,
            "share_nonfossil_pct": (df["gen_hydro_mu"] + df["gen_nuclear_mu"] + df["gen_res_mu"]) / total * 100,
        }
        for col, calc in targets.items():
            if col not in df.columns:
                continue
            bad = (df[col] - calc).abs() > SHARE_TOL_PP
            if bad.any():
                dates = sorted(df.loc[bad, "date"].astype(str).str[:10].unique())
                fail(label, f"{col}: {len(dates)} date(s) differ from gen columns by >{SHARE_TOL_PP} pt: {dates}")
            else:
                ok(label, f"{col} agrees with gen columns (within {SHARE_TOL_PP} pt)")

    if "freq_fvi" in df.columns:
        fvi = df["freq_fvi"]
        out = fvi.notna() & ~fvi.between(0, FVI_MAX)
        high = fvi.between(FVI_WARN, FVI_MAX, inclusive="neither")
        if out.any():
            dates = sorted(df.loc[out, "date"].astype(str).str[:10].unique())
            fail(label, f"freq_fvi: {len(dates)} date(s) outside [0, {FVI_MAX}]: {dates}")
        elif high.any():
            dates = sorted(df.loc[high, "date"].astype(str).str[:10].unique())
            warn(label, f"freq_fvi: {len(dates)} date(s) above {FVI_WARN} (unusual): {dates}")
        else:
            ok(label, f"freq_fvi within [0, {FVI_WARN}]")

    # A zero national maximum demand on a day with energy met is a source error
    # (24.03.2020), nulled by _reconcile_daily in the parsers.
    if {"max_demand_met_total_mw", "energy_met_total_mu"} <= set(df.columns):
        zero = (df["max_demand_met_total_mw"] == 0) & (df["energy_met_total_mu"] > 0)
        if zero.any():
            dates = sorted(df.loc[zero, "date"].astype(str).str[:10].unique())
            fail(label, f"max_demand_met_total_mw is 0 on {len(dates)} day(s) with energy met: {dates}")
        else:
            ok(label, "no zero maximum demand on a day with energy met")
