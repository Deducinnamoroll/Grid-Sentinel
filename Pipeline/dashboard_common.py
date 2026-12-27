"""Paths, loaders and rounding shared by the dashboard's data builders."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "Dataset"
OUT_DIR = REPO_ROOT / "dashboard" / "public" / "data"
LEGACY_FILE = OUT_DIR / "dashboard.json"  # pre-tabs single file, removed on build

STUDY1_DIR = REPO_ROOT / "ML" / "Study1"
STUDY2_DIR = REPO_ROOT / "ML" / "Study2"

STUDY1_DAILY_SLIM_COLS = [
    "date",
    "max_demand_met_total_mw",
    "energy_met_total_mu",
    "share_res_pct",
    "gen_coal_mu",
    "gen_lignite_mu",
    "gen_hydro_mu",
    "gen_nuclear_mu",
    "gen_gas_mu",
    "gen_res_mu",
    "gen_total_mu",
    "freq_fvi",
    "freq_pct_below_499",
    "freq_pct_above_5005",
]


def _load_module(name, path):
    """Both ML/Study1/features.py and ML/Study2/features.py are literally
    named features.py -- a plain sys.path import would silently return
    whichever one Python happened to import first. Load each by explicit
    file path instead, same pattern ML/Study2/features.py itself uses to
    load Study 1's module for the residual signal."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gain_share(model, cols, top=10):
    """Top inputs by share of total gain, in percent. Gain (how much each
    input's splits improved the fit) replaced split counts on 2026-12-23:
    counts favour inputs with many distinct values, and hid that the
    violation model leans most on the distance from 50 Hz."""
    g = pd.Series(model.booster_.feature_importance("gain"), index=cols)
    out = (g / g.sum() * 100).round(1).sort_values(ascending=False).head(top).reset_index()
    out.columns = ["feature", "importance"]
    return out


def clean_records(df):
    """NaN isn't valid JSON, convert to None so json.dump emits `null`."""
    return json.loads(df.to_json(orient="records", date_format="iso"))


# ---------------------------------------------------------------------------
# Per-tab builders (dashboard tabs, 2026-11-08)
# ---------------------------------------------------------------------------

REGIONS = ["nr", "wr", "sr", "er", "ner"]
CORRIDORS = ["er_nr", "er_wr", "er_sr", "er_ner", "ner_nr", "wr_nr", "wr_sr"]
XB_COUNTRIES = ["bhutan", "nepal", "bangladesh", "myanmar"]


def columnar(df, digits=None):
    """{"col": [values...]} with NaN -> None. `digits` maps column -> round()
    precision; 0 turns the column into ints. Columnar beats row records here
    because the key names are not repeated once per row."""
    digits = digits or {}
    out = {}
    for c in df.columns:
        s = df[c]
        if c in digits:
            s = s.round(digits[c])
        vals = s.tolist()
        if digits.get(c) == 0:
            out[c] = [None if pd.isna(v) else int(v) for v in vals]
        else:
            out[c] = [None if (isinstance(v, float) and np.isnan(v)) else v for v in vals]
    return out


def _fnum(v, nd=2):
    if v is None or pd.isna(v):
        return None
    return int(round(float(v))) if nd == 0 else round(float(v), nd)


def _load_daily():
    df = pd.read_csv(DATASET_DIR / "study1_daily.csv", parse_dates=["date"])
    # .copy() de-fragments the 180-column frame (pandas PerformanceWarning).
    df = df.sort_values("date").reset_index(drop=True).copy()
    return df
