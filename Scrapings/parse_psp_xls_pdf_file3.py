import glob
import sys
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
from psp_pdf_scada import parse_pdf
from psp_scada import _xls_parse_timeseries, _xls_parse_timeseries_records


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
            elif "time" in lbl and "maximum demand met" in lbl:
                for r in list(col_map):
                    j = col_map.get(r)
                    v = cell(i, j) if j is not None else None
                    if v is not None and not pd.isna(v):
                        result[f"time_max_demand_met_{r.lower()}"] = str(v).strip()
                    else:
                        result[f"time_max_demand_met_{r.lower()}"] = None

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

    Instead of emitting one set of columns per individual corridor (~340 cols),
    we read only the pre-summed subtotal rows that the sheet already provides:
        ER-NR, ER-WR, ER-SR, ER-NER, NER-NR, WR-NR, WR-SR

    Each subtotal row layout (10 cols):
        col0 = pair label (e.g. "ER-NR")
        col1..5 = NaN padding (merged cells in Excel)
        col6 = import MU
        col7 = export MU
        col8 = NaN (merged)
        col9 = net MU

    Emitted columns (21 total):
        ir_<pair>_import_mu, ir_<pair>_export_mu, ir_<pair>_net_mu
    e.g. ir_er_nr_import_mu, ir_er_nr_export_mu, ir_er_nr_net_mu
    """
    PAIR_LABELS = {"ER-NR", "ER-WR", "ER-SR", "ER-NER", "NER-NR", "WR-NR", "WR-SR"}
    result = {}

    for _, row in df.iterrows():
        label = str(row.iloc[0]).strip()
        if label not in PAIR_LABELS:
            continue
        key = label.replace("-", "_").lower()  # e.g. "er_nr"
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

    # IR-Line sheet (always present in FY2025+)
    if "IR-Line" in sheets:
        df_ir = _xls_read_sheet(filepath, "IR-Line")
        row.update(_xls_parse_ir_line(df_ir))

    # CrossBorder sheet (FY2024+, optional)
    if "CrossBorder" in sheets:
        df_cb = _xls_read_sheet(filepath, "CrossBorder")
        row.update(_xls_parse_crossborder(df_cb))

    # TimeSeries sheet (FY2025+, optional) -- 15-min SCADA data, wide format
    if "TimeSeries" in sheets:
        df_ts = _xls_read_sheet(filepath, "TimeSeries")
        row.update(_xls_parse_timeseries(df_ts))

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

    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    df.to_csv(output_csv, index=False)
    print(f"\nSaved {len(df)} rows -> {output_csv}")
    print(f"Columns ({len(df.columns)}): {df.columns.tolist()}")
    return df


def build_timeseries_long(input_path, output_csv):
    """
    Long/tidy builder for Study 2 (frequency-violation classifier): one row
    per 15-min block per day.

    Columns: date, time, hhmm, [15-min SCADA cols], [MOP_E daily cols],
             [IR-Line corridor cols], [CrossBorder cols].

    MOP_E / IR-Line / CrossBorder daily values are repeated across all 96
    rows of that day (same broadcast pattern as Study 1).

    Only XLS files with a TimeSeries sheet (FY2025+) contribute rows.
    """
    p = Path(input_path)
    if p.is_file():
        files = [p]
    elif p.is_dir():
        files = sorted(p.rglob("*.xls")) + sorted(p.rglob("*.xlsx"))
        files = sorted(files, key=lambda f: f.name)
    else:
        files = [Path(f) for f in glob.glob(input_path)]

    if not files:
        print(f"ERROR: no files found at '{input_path}'")
        return pd.DataFrame()

    print(f"Found {len(files)} file(s).")
    all_rows, skipped, errors = [], [], []

    for f in files:
        try:
            xl = pd.ExcelFile(str(f), engine="xlrd")
            sheets = xl.sheet_names
            if "TimeSeries" not in sheets:
                skipped.append(f.name)
                continue
            if "MOP_E" not in sheets:
                errors.append((f.name, "no MOP_E sheet to read date from"))
                continue

            df_mop = _xls_read_sheet(str(f), "MOP_E")
            date = _xls_find_date(df_mop)
            if date is None:
                errors.append((f.name, "could not extract date"))
                continue

            # ── daily features to broadcast ──────────────────────────────────
            # IR-Line is included as 7 region-pair aggregates (ir_er_nr_*, etc.)
            # rather than individual corridors. CrossBorder xb_* kept for
            # transnational flow context.
            daily = {}
            daily.update(_xls_parse_mop_e(df_mop))
            if "IR-Line" in sheets:
                daily.update(_xls_parse_ir_line(_xls_read_sheet(str(f), "IR-Line")))
            if "CrossBorder" in sheets:
                daily.update(_xls_parse_crossborder(_xls_read_sheet(str(f), "CrossBorder")))
            daily["date"] = date
            _reconcile_daily(daily)
            daily.pop("date")

            # ── 15-min records ───────────────────────────────────────────────
            df_ts = _xls_read_sheet(str(f), "TimeSeries")
            records = _xls_parse_timeseries_records(df_ts)
            if not records:
                has_time_header = any(
                    str(df_ts.iloc[i, 0]).strip().upper() == "TIME" for i in range(min(10, len(df_ts)))
                )
                if has_time_header:
                    skipped.append(f.name + " (TimeSeries header present but no data rows)")
                else:
                    errors.append((f.name, "TimeSeries sheet present but unparseable"))
                continue

            for rec in records:
                rec["date"] = date
                rec.update(daily)  # broadcast daily features onto every 15-min row
                all_rows.append(rec)

        except Exception as e:
            errors.append((f.name, str(e)))

    print(
        f"\nProcessed {len(files)}: {len(all_rows)} rows from "
        f"{len(files) - len(skipped) - len(errors)} file(s), "
        f"{len(skipped)} skipped (no TimeSeries sheet), {len(errors)} failed."
    )
    if errors:
        print(f"\nErrors ({len(errors)}):")
        for name, e in errors:
            print(f"  {name}: {e}")

    if not all_rows:
        pd.DataFrame().to_csv(output_csv, index=False)
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    front = ["date", "time", "hhmm"]
    df = df[front + [c for c in df.columns if c not in front]]
    df = df.sort_values(["date", "hhmm"]).reset_index(drop=True)
    df.to_csv(output_csv, index=False)
    print(f"\nSaved {len(df)} rows (long format) -> {output_csv}")
    print(f"Columns ({len(df.columns)}): {df.columns.tolist()}")
    return df


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "long":
        build_timeseries_long(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3:
        build_dataset(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 2:
        r = parse_file(sys.argv[1])
        if r:
            for k, v in r.items():
                print(f"{k}: {v}")
        else:
            print("Failed to parse -- see warnings above.")
    else:
        print("Usage: python parse_psp.py INPUT_DIR OUTPUT_CSV              (wide, one row per day)")
        print(
            "   or: python parse_psp.py long INPUT_DIR OUTPUT_CSV        (long, one row per 15-min block; FY2025+ only)"
        )
        print("   or: python parse_psp.py single_file.pdf")
        print("   or: python parse_psp.py single_file.xls")
