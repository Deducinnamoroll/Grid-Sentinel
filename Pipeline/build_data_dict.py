"""
build_data_dict.py -- Generate the Grid-Sentinel data dictionary.

Reads column names from the four output CSVs and writes
Dataset/data_dictionary.xlsx. The workbook has five sheets:

    study1_daily    -- 144 columns from File2_Raw parsings
    study2_scada    -- 166 columns from File3_Raw parsings (15-min slot level)
    study1_hourly   -- 151 columns (study1_daily PSP cols joined onto hourly load)
    study3_states   -- 10 columns, section C state-level power supply position (long format)
    master          -- Union of all unique column names across the four datasets

plus one sheet per supporting dataset (added 2026-12-23): weather_daily,
weather_forecast_d1, cea_outages_daily, cea_hydro_daily, cea_coal_daily,
cea_coal_monthly, gridindia_forecast_error_daily. Their columns are described
in SUPPORT below, per file, since names like `date`, `state` and `capacity_mw`
mean something different in each. They are not in the master sheet.

Each sheet has the columns:
    column_name, datasets, unit, source_section, schema_start_date, notes

Requires: pandas, openpyxl

Usage:
    python Pipeline/build_data_dict.py
    python Pipeline/build_data_dict.py --output path/to/custom.xlsx
"""

import argparse
import sys
from pathlib import Path

import pandas as pd
from data_dict_common import DATASET_DIR, OUT_XLSX, STUDY1_D, STUDY1_H, STUDY2, STUDY3
from data_dict_entries import KNOWN
from data_dict_sources import SUPPORT

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study2_io  # noqa: E402

# ── Inference fallback ────────────────────────────────────────────────────────


def _infer_unit(col: str) -> str:
    if col.endswith("_mw"):
        return "MW"
    if col.endswith("_mu"):
        return "MU"
    if col.endswith("_pct"):
        return "%"
    if col.endswith("_hz"):
        return "Hz"
    if col.endswith("_fvi"):
        return "%"
    if col == "date":
        return "date"
    if col == "datetime":
        return "datetime"
    if col == "hhmm":
        return "integer (HHMM)"
    if col == "time":
        return "HH:MM"
    return ""


def _lookup(col: str) -> tuple[str, str, str, str]:
    """Return (unit, source_section, schema_start_date, notes) for a column."""
    if col in KNOWN:
        return KNOWN[col]
    return (_infer_unit(col), "", "", "")


def _support_sheet(stem: str) -> pd.DataFrame:
    cols = _read_cols(DATASET_DIR / f"{stem}.csv")
    known = SUPPORT[stem]
    missing = [c for c in cols if c not in known]
    if missing:
        raise SystemExit(f"build_data_dict: SUPPORT['{stem}'] has no entry for {missing}")
    return pd.DataFrame(
        [
            {
                "column_name": c,
                "datasets": stem,
                "unit": known[c][0],
                "source_section": known[c][1],
                "schema_start_date": known[c][2],
                "notes": known[c][3],
            }
            for c in cols
        ]
    )


# ── Sheet builder ─────────────────────────────────────────────────────────────


def _build_sheet(cols: list[str], datasets: list[str]) -> pd.DataFrame:
    rows = []
    dataset_str = ", ".join(datasets)
    for col in cols:
        unit, section, start, notes = _lookup(col)
        rows.append(
            {
                "column_name": col,
                "datasets": dataset_str,
                "unit": unit,
                "source_section": section,
                "schema_start_date": start,
                "notes": notes,
            }
        )
    return pd.DataFrame(rows)


def _read_cols(path: Path) -> list[str]:
    import csv

    with open(path, newline="", encoding="utf-8") as fh:
        return next(csv.reader(fh))


# ── Writer ────────────────────────────────────────────────────────────────────


def _col_widths(df: pd.DataFrame) -> dict[str, int]:
    """Compute reasonable column widths for Excel."""
    widths = {}
    for col in df.columns:
        max_data = df[col].astype(str).str.len().max() if len(df) else 0
        widths[col] = min(max(len(col), int(max_data)), 80)
    return widths


def write_xlsx(output: Path) -> None:
    missing = [p for p in [STUDY1_D, STUDY1_H, STUDY2, STUDY3] if not p.exists()]
    if missing:
        print(f"  ERROR: missing dataset file(s): {[str(p) for p in missing]}")
        print("  Run build_all.py first.")
        raise SystemExit(1)

    cols_d = _read_cols(STUDY1_D)
    cols_h = _read_cols(STUDY1_H)
    # study2_scada.csv is stored slim; document the columns as published and as
    # load_study2() returns them (slim file + study1_daily join).
    cols_2 = study2_io.wide_columns(STUDY2, STUDY1_D)
    cols_3 = _read_cols(STUDY3)

    df_d = _build_sheet(cols_d, ["study1_daily"])
    df_2 = _build_sheet(cols_2, ["study2_scada"])
    df_h = _build_sheet(cols_h, ["study1_hourly"])
    df_3 = _build_sheet(cols_3, ["study3_states"])

    # Master sheet: union of all unique columns, listing which datasets include each
    all_cols_ordered: list[str] = []
    seen: set[str] = set()
    for col in cols_d + cols_2 + cols_h + cols_3:
        if col not in seen:
            all_cols_ordered.append(col)
            seen.add(col)

    master_rows = []
    for col in all_cols_ordered:
        in_d = col in cols_d
        in_2 = col in cols_2
        in_h = col in cols_h
        in_3 = col in cols_3
        ds_list = []
        if in_d:
            ds_list.append("study1_daily")
        if in_2:
            ds_list.append("study2_scada")
        if in_h:
            ds_list.append("study1_hourly")
        if in_3:
            ds_list.append("study3_states")
        unit, section, start, notes = _lookup(col)
        master_rows.append(
            {
                "column_name": col,
                "datasets": ", ".join(ds_list),
                "unit": unit,
                "source_section": section,
                "schema_start_date": start,
                "notes": notes,
            }
        )
    df_master = pd.DataFrame(master_rows)

    support = [(stem, _support_sheet(stem)) for stem in SUPPORT if (DATASET_DIR / f"{stem}.csv").exists()]

    output.parent.mkdir(exist_ok=True)
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, df in [
            ("study1_daily", df_d),
            ("study2_scada", df_2),
            ("study1_hourly", df_h),
            ("study3_states", df_3),
            ("master", df_master),
        ] + support:
            df.to_excel(writer, sheet_name=sheet_name[:31], index=False)

            ws = writer.sheets[sheet_name[:31]]
            widths = _col_widths(df)
            for i, col in enumerate(df.columns, start=1):
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = widths[col] + 2

            # Freeze the header row
            ws.freeze_panes = "A2"

        print(f"  Wrote {output}")
        for sheet_name, df in [
            ("study1_daily", df_d),
            ("study2_scada", df_2),
            ("study1_hourly", df_h),
            ("study3_states", df_3),
            ("master", df_master),
        ] + support:
            filled = (df["notes"] != "").sum()
            print(f"    {sheet_name}: {len(df)} columns, {filled} with notes")


# ── Main ──────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Dataset/data_dictionary.xlsx for Grid-Sentinel.")
    parser.add_argument("--output", type=Path, default=OUT_XLSX, help=f"Output path (default: {OUT_XLSX})")
    args = parser.parse_args()

    print(f"\n{'=' * 60}")
    print("  Grid-Sentinel -- build_data_dict.py")
    print(f"{'=' * 60}\n")

    write_xlsx(args.output)

    print("\n  Done.\n")


if __name__ == "__main__":
    main()
