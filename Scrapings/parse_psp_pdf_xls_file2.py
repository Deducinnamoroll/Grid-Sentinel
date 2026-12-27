"""
Parser for Grid-India / POSOCO Daily PSP Reports.

Supports:
  - PDF format (2019–2022 era, pdfplumber-based)
  - XLS format (2023+ era, xlrd/pandas-based)

New features vs. original parser
─────────────────────────────────
  ① Regional IE Schedule + OD/UD    (ie_schedule_*_mu, ie_odud_*_mu)
  ② Regional outage breakdown        (outage_central_nr/wr/… _mw, outage_state_*)
  ③ Diversity factors                (diversity_regional, diversity_state)
  ④ XLS-only: CrossBorder sheet      (xb_export_*, xb_import_*, xb_net_*)
  ⑤ XLS-only: Solar / Non-Solar peak (solar_hr_peak_mw, nonsolar_hr_peak_mw, …)

CrossBorder decision (item ④):
  Kept. It distinguishes mechanism-level cross-border flows (GNA/PPA, IDAM, RTM,
  exchange-wise) that are NOT visible in the simple transnational totals. Adds
  ~12 columns starting FY2024 only; PDF rows get NaN for these.

Solar/Non-Solar peak (item ⑤):
  Kept. A single daily indicator of solar-hour vs. non-solar-hour system stress.
  Very likely to help the grid-stress classifier. Adds 4 columns from FY2024;
  PDF rows and earlier XLS rows get NaN.

Usage:
    python parse_psp.py /path/to/folder/ output.csv
    python parse_psp.py single_file.pdf
    python parse_psp.py single_file.xls
"""

import glob
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from psp_common import (
    _reconcile_daily,
    _to_float,
    _xls_col_map,
    _xls_find_date,
    _xls_parse_crossborder,
    _xls_read_sheet,
)
from psp_pdf_daily import parse_pdf

# Earliest date this dataset is documented to cover (see ROADMAP.md). A few
# older PDFs (pre-2021 template, no subject line) have a typo'd year in their
# own "Date of Reporting" field -- e.g. 15.08.20_NLDC_PSP.pdf literally prints
# "15-Aug-14" -- which the parser has no way to detect from that file alone
# (no subject line to cross-check against). Rows dated before this are source
# typos, not real data, and are dropped in build_dataset() rather than shipped
# as bogus all-null rows.
MIN_VALID_DATE = datetime(2018, 12, 1).date()


def _xls_parse_mop_e(df):
    """
    Parse the MOP_E sheet of an XLS file.
    Mirrors all the PDF section parsers but works on the flat DataFrame.
    Returns a dict of features.
    """
    result = {}
    nrows = len(df)

    # ── helper ──────────────────────────────────────────────────────────────
    def cell(r, c):
        return df.iloc[r, c] if r < nrows and c < df.shape[1] else None

    def fval(r, c):
        return _to_float(cell(r, c))

    # ── locate key structural rows ──────────────────────────────────────────
    # We scan col 0 for known labels (case-insensitive)
    label_rows = {}  # label_key -> row_index
    for i, row in df.iterrows():
        lbl = str(row.iloc[0]).strip().lower() if not pd.isna(row.iloc[0]) else ""
        if lbl:
            label_rows[lbl] = i

    def find_row(substring):
        for lbl, idx in label_rows.items():
            if substring in lbl:
                return idx
        return None

    # ── Section A: regional summary ─────────────────────────────────────────
    # Header row has NR/WR/SR/ER/NER/TOTAL in it; find it
    header_row = None
    for i, row in df.iterrows():
        vals = [str(v).strip() for v in row if not pd.isna(v)]
        if "NR" in vals and "WR" in vals and "SR" in vals:
            header_row = i
            break

    if header_row is not None:
        col_map = _xls_col_map(df, header_row)

        def get_region(row_idx, r):
            j = col_map.get(r) or col_map.get("TOTAL") if r in ("TOTAL", "Total") else col_map.get(r)
            return fval(row_idx, j) if j is not None else None

        for i in range(header_row + 1, min(header_row + 20, nrows)):
            lbl = str(df.iloc[i, 0]).strip().lower() if not pd.isna(df.iloc[i, 0]) else ""
            if not lbl:
                continue

            def gr(r):
                j = col_map.get(r)
                return fval(i, j) if j is not None else None

            # Shortage first: since 2026-08-05 NLDC labels it "Shoratge (MW) during Evening
            # Peak hr" (sic), which also contains "evening peak". Checked second, it was
            # written into evening_peak_demand_* and peak_shortage_* stayed empty.
            is_shortage = "shortage" in lbl or "shoratge" in lbl
            if is_shortage and "peak" in lbl:
                for r in list(col_map):
                    result[f"peak_shortage_{r.lower()}_mw"] = gr(r)
            elif "evening peak" in lbl or "(at 19:00" in lbl or "(at 1900" in lbl:
                for r in list(col_map):
                    result[f"evening_peak_demand_{r.lower()}_mw"] = gr(r)
            elif "energy met" in lbl and "shortage" not in lbl:
                for r in list(col_map):
                    result[f"energy_met_{r.lower()}_mu"] = gr(r)
            elif "hydro gen" in lbl:
                for r in list(col_map):
                    result[f"hydro_gen_{r.lower()}_mu"] = gr(r)
            elif "wind gen" in lbl:
                for r in list(col_map):
                    result[f"wind_gen_{r.lower()}_mu"] = gr(r)
            elif "solar gen" in lbl:
                for r in list(col_map):
                    result[f"solar_gen_{r.lower()}_mu"] = gr(r)
            elif "energy shortage" in lbl:
                for r in list(col_map):
                    result[f"energy_shortage_{r.lower()}_mu"] = gr(r)
            elif (
                ("maximum demand met" in lbl or "demand met during" in lbl)
                and not lbl.lstrip().startswith("time")
                and "hour" not in lbl
            ):
                for r in list(col_map):
                    result[f"max_demand_met_{r.lower()}_mw"] = gr(r)

    # ── Section B: frequency ─────────────────────────────────────────────────
    freq_header = None
    for i, row in df.iterrows():
        vals = [str(v).strip() for v in row if not pd.isna(v)]
        if "FVI" in vals:
            freq_header = i
            break
    if freq_header is not None:
        for i in range(freq_header + 1, min(freq_header + 5, nrows)):
            lbl = str(df.iloc[i, 0]).strip().lower() if not pd.isna(df.iloc[i, 0]) else ""
            if "all india" in lbl:
                row = df.iloc[i]
                result["freq_fvi"] = _to_float(row.iloc[1]) if len(row) > 1 else None
                result["freq_pct_below_497"] = _to_float(row.iloc[2]) if len(row) > 2 else None
                result["freq_pct_497_498"] = _to_float(row.iloc[3]) if len(row) > 3 else None
                result["freq_pct_498_499"] = _to_float(row.iloc[4]) if len(row) > 4 else None
                result["freq_pct_below_499"] = _to_float(row.iloc[5]) if len(row) > 5 else None
                result["freq_pct_499_5005"] = _to_float(row.iloc[6]) if len(row) > 6 else None
                result["freq_pct_above_5005"] = _to_float(row.iloc[7]) if len(row) > 7 else None
                break

    # ── Section D: transnational ─────────────────────────────────────────────
    for i, row in df.iterrows():
        vals_lower = [str(v).strip().lower() for v in row if not pd.isna(v)]
        if "bhutan" in vals_lower:
            # This is the header row; actual row is below
            bhutan_col = next((j for j, v in enumerate(row) if str(v).strip().lower() == "bhutan"), None)
            nepal_col = next((j for j, v in enumerate(row) if str(v).strip().lower() == "nepal"), None)
            bd_col = next((j for j, v in enumerate(row) if "bangladesh" in str(v).strip().lower()), None)
            godda_col = next((j for j, v in enumerate(row) if "godda" in str(v).strip().lower()), None)
            # scan next rows for "actual"
            for k in range(i + 1, min(i + 5, nrows)):
                lbl = str(df.iloc[k, 0]).strip().lower() if not pd.isna(df.iloc[k, 0]) else ""
                if "actual" in lbl:
                    result["trans_bhutan_mu"] = fval(k, bhutan_col) if bhutan_col else None
                    result["trans_nepal_mu"] = fval(k, nepal_col) if nepal_col else None
                    result["trans_bangladesh_mu"] = fval(k, bd_col) if bd_col else None
                    # Godda -> Bangladesh (new in 2024)
                    if godda_col:
                        result["trans_godda_bangladesh_mu"] = fval(k, godda_col)
                    break
            break

    # ── Section E: regional import/export ───────────────────────────────────
    ie_header = None
    for i, row in df.iterrows():
        lbl = str(row.iloc[0]).strip().lower() if not pd.isna(row.iloc[0]) else ""
        if "import/export by regions" in lbl or "e. import/export" in lbl:
            ie_header = i
            break

    if ie_header is not None:
        # Find the NR/WR/… header row right below
        for i in range(ie_header + 1, min(ie_header + 4, nrows)):
            vals = [str(v).strip() for v in df.iloc[i] if not pd.isna(v)]
            if "NR" in vals and "WR" in vals:
                ie_col_map = _xls_col_map(df, i)
                # Scan the next ~6 rows for Schedule/Actual/OD
                for k in range(i + 1, min(i + 7, nrows)):
                    lbl = str(df.iloc[k, 0]).strip().lower() if not pd.isna(df.iloc[k, 0]) else ""
                    if "schedule" in lbl:
                        prefix = "ie_schedule"
                    elif "actual" in lbl:
                        prefix = "ie_actual"
                    elif "o/d" in lbl or "od" in lbl:
                        prefix = "ie_odud"
                    else:
                        continue
                    for r, j in ie_col_map.items():
                        col_key = r.lower() if r not in ("TOTAL", "Total") else "total"
                        result[f"{prefix}_{col_key}_mu"] = fval(k, j)
                break

    # ── Section F: generation outage ─────────────────────────────────────────
    out_header = None
    for i, row in df.iterrows():
        lbl = str(row.iloc[0]).strip().lower() if not pd.isna(row.iloc[0]) else ""
        if "generation outage" in lbl:
            out_header = i
            break

    if out_header is not None:
        for i in range(out_header + 1, min(out_header + 4, nrows)):
            vals = [str(v).strip() for v in df.iloc[i] if not pd.isna(v)]
            if "NR" in vals and "WR" in vals:
                out_col_map = _xls_col_map(df, i)
                for k in range(i + 1, min(i + 6, nrows)):
                    lbl = str(df.iloc[k, 0]).strip().lower() if not pd.isna(df.iloc[k, 0]) else ""
                    if "central sector" in lbl:
                        prefix = "outage_central"
                    elif "state sector" in lbl:
                        prefix = "outage_state"
                    elif lbl == "total":
                        prefix = "outage_total"
                    else:
                        continue
                    for r, j in out_col_map.items():
                        col_key = r.lower() if r not in ("TOTAL", "Total") else "total"
                        result[f"{prefix}_{col_key}_mw"] = fval(k, j)
                break

    # ── Section G: sourcewise generation ─────────────────────────────────────
    gen_header = None
    for i, row in df.iterrows():
        lbl = str(row.iloc[0]).strip().lower() if not pd.isna(row.iloc[0]) else ""
        if "sourcewise generation" in lbl.replace("-", ""):  # "Source-wise" from 2026-12-04
            gen_header = i
            break

    if gen_header is not None:
        for i in range(gen_header + 1, min(gen_header + 4, nrows)):
            vals = [str(v).strip() for v in df.iloc[i] if not pd.isna(v)]
            if "NR" in vals and "All India" in vals:
                gen_col_map = _xls_col_map(df, i)
                ai_col = gen_col_map.get("All India")
                if ai_col is None:
                    break
                source_map = {
                    "coal": "gen_coal_mu",
                    "lignite": "gen_lignite_mu",
                    "hydro": "gen_hydro_mu",
                    "nuclear": "gen_nuclear_mu",
                    "gas": "gen_gas_mu",
                    "res": "gen_res_mu",
                    "total": "gen_total_mu",
                }
                for k in range(i + 1, min(i + 10, nrows)):
                    lbl = str(df.iloc[k, 0]).strip().lower() if not pd.isna(df.iloc[k, 0]) else ""
                    val = fval(k, ai_col)
                    for key, col_name in source_map.items():
                        if lbl.startswith(key):
                            result[col_name] = val
                            break
                break

    # Share rows -- All India value is the last non-NaN numeric in the row
    for i, row in df.iterrows():
        lbl = str(row.iloc[0]).strip().lower() if not pd.isna(row.iloc[0]) else ""
        if "share of res" in lbl:
            vals = [_to_float(v) for v in row.iloc[1:] if _to_float(v) is not None]
            result["share_res_pct"] = vals[-1] if vals else None
        elif "share of non" in lbl:
            vals = [_to_float(v) for v in row.iloc[1:] if _to_float(v) is not None]
            result["share_nonfossil_pct"] = vals[-1] if vals else None

    # ── Section H: diversity factors ─────────────────────────────────────────
    for i, row in df.iterrows():
        lbl = str(row.iloc[0]).strip().lower() if not pd.isna(row.iloc[0]) else ""
        if "based on regional" in lbl:
            # value sits in col 2 in XLS (col 1 is NaN)
            val = next((_to_float(v) for v in row.iloc[1:] if _to_float(v) is not None), None)
            result["diversity_regional"] = val
        elif "based on state" in lbl:
            val = next((_to_float(v) for v in row.iloc[1:] if _to_float(v) is not None), None)
            result["diversity_state"] = val
        elif "all india demand diversity factor" in lbl:
            # Older single-factor layout: map combined value to regional.
            val = next((_to_float(v) for v in row.iloc[1:] if _to_float(v) is not None), None)
            if val is not None:
                result.setdefault("diversity_regional", val)

    # ── Section I (2024+): solar / non-solar peak ────────────────────────────
    # Structure: row with "Solar hr" in col 4, max-demand in col 5, shortage in col 8
    for i, row in df.iterrows():
        for j, cell in enumerate(row):
            lbl = str(cell).strip().lower() if not pd.isna(cell) else ""
            if lbl == "solar hr":
                result["solar_hr_peak_mw"] = _to_float(row.iloc[j + 1]) if j + 1 < len(row) else None
                result["solar_hr_shortage_mw"] = _to_float(row.iloc[j + 4]) if j + 4 < len(row) else None
            elif lbl == "non-solar hr":
                result["nonsolar_hr_peak_mw"] = _to_float(row.iloc[j + 1]) if j + 1 < len(row) else None
                result["nonsolar_hr_shortage_mw"] = _to_float(row.iloc[j + 4]) if j + 4 < len(row) else None

    return result


def _xls_parse_ir_line(df):
    """
    Parse the IR-Line sheet -- inter-regional exchange aggregated to region pairs.

    Reads the pre-summed subtotal rows the sheet provides (cols: 0=pair label,
    6=import MU, 7=export MU, 9=net MU). Present from FY2023 onwards.
    Emits ir_<pair>_import_mu / _export_mu / _net_mu  (e.g. ir_er_nr_import_mu).
    """
    PAIR_LABELS = {"ER-NR", "ER-WR", "ER-SR", "ER-NER", "NER-NR", "WR-NR", "WR-SR"}
    result = {}
    for _, row in df.iterrows():
        label = str(row.iloc[0]).strip()
        if label not in PAIR_LABELS:
            continue
        key = label.replace("-", "_").lower()
        result[f"ir_{key}_import_mu"] = _to_float(row.iloc[6]) if len(row) > 6 else None
        result[f"ir_{key}_export_mu"] = _to_float(row.iloc[7]) if len(row) > 7 else None
        result[f"ir_{key}_net_mu"] = _to_float(row.iloc[9]) if len(row) > 9 else None
    return result


def parse_xls(filepath):
    """Parse a single PSP XLS file -> dict of daily features."""
    xl = pd.ExcelFile(filepath, engine="xlrd")
    sheets = xl.sheet_names

    row = {}

    # MOP_E sheet (always present)
    if "MOP_E" in sheets:
        df_mop = _xls_read_sheet(filepath, "MOP_E")
        date = _xls_find_date(df_mop)
        if date is None:
            print(f"  WARNING: could not extract date from {Path(filepath).name}")
            return None
        row["date"] = date
        row.update(_xls_parse_mop_e(df_mop))
    else:
        print(f"  WARNING: no MOP_E sheet in {Path(filepath).name}")
        return None

    # CrossBorder sheet (FY2024+, optional)
    if "CrossBorder" in sheets:
        df_cb = _xls_read_sheet(filepath, "CrossBorder")
        row.update(_xls_parse_crossborder(df_cb))

    # IR-Line sheet (inter-regional corridor flows; FY2023+, optional)
    if "IR-Line" in sheets:
        df_ir = _xls_read_sheet(filepath, "IR-Line")
        row.update(_xls_parse_ir_line(df_ir))

    return row


# ═══════════════════════════════════════════════════════════════════════════════
# ── DISPATCHER ────────────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


def parse_file(filepath):
    """Dispatch to PDF or XLS parser based on extension."""
    ext = Path(filepath).suffix.lower()
    if ext == ".pdf":
        return _reconcile_daily(parse_pdf(str(filepath)))
    elif ext in (".xls", ".xlsx"):
        return _reconcile_daily(parse_xls(str(filepath)))
    else:
        print(f"  WARNING: unsupported extension '{ext}' -- {Path(filepath).name}")
        return None


def build_dataset(input_path, output_csv):
    p = Path(input_path)
    if p.is_file():
        files = [p]
    elif p.is_dir():
        files = sorted(p.rglob("*.pdf")) + sorted(p.rglob("*.xls")) + sorted(p.rglob("*.xlsx"))
        files = sorted(files, key=lambda f: f.name)
    else:
        files = [Path(f) for f in glob.glob(input_path)]

    if not files:
        print(f"ERROR: no files found at '{input_path}'")
        return pd.DataFrame()

    print(f"Found {len(files)} file(s).")
    rows, errors = [], []

    for f in files:
        try:
            r = parse_file(f)
            if r:
                rows.append(r)
            else:
                errors.append((f.name, "could not extract"))
        except Exception as e:
            errors.append((f.name, str(e)))

    print(f"\nProcessed {len(files)}: {len(rows)} OK, {len(errors)} failed.")
    if errors:
        print(f"\nErrors ({len(errors)}):")
        for name, e in errors:
            print(f"  {name}: {e}")

    if not rows:
        pd.DataFrame().to_csv(output_csv, index=False)
        return pd.DataFrame()

    df = pd.DataFrame(rows)

    # Drop rows with an implausibly early date -- these are source-level
    # typos in the raw PDF's own date field (see MIN_VALID_DATE), not real
    # data. Only affects PDFs old enough to lack a subject line to cross-check.
    if "date" in df.columns:
        bad_date_mask = df["date"] < MIN_VALID_DATE
        if bad_date_mask.any():
            bad_dates = sorted(df.loc[bad_date_mask, "date"].astype(str).tolist())
            print(f"Dropped {bad_date_mask.sum()} row(s) with implausible date (source typo): {bad_dates}")
            df = df.loc[~bad_date_mask].reset_index(drop=True)

    # Dedup: a date may appear twice (PDF + XLS for the same day, or era
    # overlap). Keep the richest row (most non-null fields).
    if "date" in df.columns and df["date"].duplicated().any():
        n_dup = int(df["date"].duplicated().sum())
        df["_nonnull"] = df.notna().sum(axis=1)
        df = df.sort_values(["date", "_nonnull"]).drop_duplicates("date", keep="last").drop(columns="_nonnull")
        print(f"Deduplicated {n_dup} duplicate-date row(s).")
    df = df.sort_values("date").reset_index(drop=True)
    df.to_csv(output_csv, index=False)
    print(f"\nSaved {len(df)} rows -> {output_csv}")
    print(f"Columns ({len(df.columns)}): {df.columns.tolist()}")
    return df


def main():
    if len(sys.argv) == 3:
        build_dataset(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 2:
        r = parse_file(sys.argv[1])
        if r:
            for k, v in r.items():
                print(f"{k}: {v}")
        else:
            print("Failed to parse -- see warnings above.")
    else:
        print("Usage: python parse_psp.py INPUT_DIR OUTPUT_CSV")
        print("   or: python parse_psp.py single_file.pdf")
        print("   or: python parse_psp.py single_file.xls")


if __name__ == "__main__":
    main()
