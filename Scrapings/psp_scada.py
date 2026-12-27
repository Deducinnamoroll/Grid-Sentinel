"""The 15-minute SCADA sheet: read its rows and blank out dropouts."""

import re

import pandas as pd
from psp_common import _to_float


def _parse_timeseries_time_cell(val):
    """
    Decode a TIME-column cell into (hh, mm). Handles three formats:
      1. datetime.time object  -- pandas coercion of XLS time cells
      2. float fraction-of-day -- xlrd type=3 surfaced as float
      3. string "H:MM:SS" or "H:MM"
    Returns (hh, mm) as ints, or None if unrecognisable.
    """
    if val is None:
        return None
    if hasattr(val, "hour") and hasattr(val, "minute"):
        return val.hour, val.minute
    try:
        f = float(val)
        if 0.0 <= f < 1.0:
            total_minutes = round(f * 24 * 60)
            hh, mm = divmod(total_minutes, 60)
            return hh % 24, mm
    except (TypeError, ValueError):
        pass
    s = str(val).strip()
    m = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", s)
    if m:
        return int(m.group(1)) % 24, int(m.group(2))
    return None


SCADA_SOURCE_COLS = (
    "nuclear_mw",
    "wind_mw",
    "solar_mw",
    "hydro_mw",
    "gas_mw",
    "thermal_mw",
    "others_mw",
    "storage_gen_mw",
)

# Every slot record carries these keys in this order, None when the report has
# no such column, so the output columns are the same for every report era.
# The two storage columns (pumped hydro and battery storage) first appear on
# 2026-05-06 (discharge, "STORAGE (PSP&BESS)") and 2026-06-01 (charging,
# "STORAGE DEMAND (PSP&BESS)"); added to the dataset 2026-11-20.
SCADA_SLOT_COLS = (
    "freq_hz",
    "demand_met_mw",
    "nuclear_mw",
    "wind_mw",
    "solar_mw",
    "hydro_mw",
    "gas_mw",
    "thermal_mw",
    "others_mw",
    "net_demand_met_mw",
    "total_gen_mw",
    "net_trans_exchange_mw",
    "storage_demand_mw",
    "storage_gen_mw",
)


def _blank_scada_dropouts(rec):
    """Turn SCADA dropout zeros into missing values, in place.

    NLDC writes 0 when a reading is missing. 0 Hz is not a real frequency (the
    real range is 49.4-50.5 Hz), and national thermal output never reaches 0 (the
    lowest real slot is about 57 GW), so a 0 there means the generation feed
    dropped out. In that case every source that reads 0 is unknown, and
    total_gen_mw is either 0 or the sum of only the sources that did report.
    demand_met_mw and net_trans_exchange_mw come from other feeds and are kept
    (net_trans_exchange_mw is a genuine 0 in ~500 normal slots).
    See Pipeline/docs/parse_psp_xls_pdf_file3_notes.md.
    """
    if rec.get("freq_hz") == 0:
        rec["freq_hz"] = None
    if rec.get("thermal_mw") == 0:
        for c in SCADA_SOURCE_COLS:
            if rec.get(c) == 0:
                rec[c] = None
        if "total_gen_mw" in rec:
            rec["total_gen_mw"] = None
    return rec


def _xls_parse_timeseries_records(df):
    """
    Parse the TimeSeries sheet into a list of per-15-min-block records --
    the shared core used by both the wide (one-row-per-day) and long
    (one-row-per-15-min-block) builders.

    Sheet layout: a header row with TIME / FREQUENCY(Hz) / DEMAND MET(MW) /
    NUCLEAR(MW) / WIND(MW) / SOLAR(MW) / HYDRO**(MW) / GAS(MW) / THERMAL(MW) /
    OTHERS*(MW) / NET DEMAND MET(MW) / TOTAL GENERATION(MW) /
    NET TRANSNATIONAL EXCHANGE(MW), followed by ~96 data rows.

    Handles all known TIME-column encodings via _parse_timeseries_time_cell().

    Returns: list of dicts, each like
        {"hhmm": "0000", "time": "00:00", "freq_hz": 49.99,
         "demand_met_mw": 147488.0, "nuclear_mw": ..., ...}
    Does NOT attach a date -- callers do that.
    """
    records = []

    # Locate header row (col 0 == "TIME")
    header_idx = None
    for i, row in df.iterrows():
        if str(row.iloc[0]).strip().upper() == "TIME":
            header_idx = i
            break
    if header_idx is None:
        return records

    def _norm(s):
        s = str(s).replace("\n", " ").replace("*", "")
        s = re.sub(r"\s+", " ", s).strip().upper()
        return s

    headers = [_norm(c) for c in df.iloc[header_idx]]

    # Most-specific labels first to avoid substring collisions
    # (e.g. "NET DEMAND MET" must be checked before plain "DEMAND MET").
    label_order = [
        ("NET TRANSNATIONAL EXCHANGE", "net_trans_exchange_mw"),
        ("NET TRANSANATIONAL EXCHANGE", "net_trans_exchange_mw"),
        ("NET DEMAND MET", "net_demand_met_mw"),
        # Before plain "DEMAND MET" and "STORAGE": charging load, part of demand met.
        ("STORAGE DEMAND", "storage_demand_mw"),
        # Discharge from pumped hydro and batteries, part of total generation.
        ("STORAGE", "storage_gen_mw"),
        ("TOTAL GENERATION", "total_gen_mw"),
        ("DEMAND MET", "demand_met_mw"),
        ("FREQUENCY", "freq_hz"),
        ("NUCLEAR", "nuclear_mw"),
        ("WIND", "wind_mw"),
        ("SOLAR", "solar_mw"),
        ("HYDRO", "hydro_mw"),
        ("GAS", "gas_mw"),
        ("THERMAL", "thermal_mw"),
        ("OTHERS", "others_mw"),
    ]

    col_metric = {}  # col_idx -> metric_key
    for j, h in enumerate(headers):
        if j == 0:
            continue
        for label, key in label_order:
            if label in h:
                col_metric[j] = key
                break

    if not col_metric:
        return records

    data_started = False
    seen = {}  # hhmm -> first record with that time
    for i in range(header_idx + 1, len(df)):
        cell_val = df.iloc[i, 0]
        if pd.isna(cell_val):
            continue  # blank separator row -- skip, don't stop
        parsed = _parse_timeseries_time_cell(cell_val)
        if parsed is None:
            if data_started:
                break  # footer/disclaimer after data -- stop
            else:
                continue  # units sub-header before data -- skip
        data_started = True
        hh, mm = parsed
        rec = {"hhmm": f"{hh:02d}{mm:02d}", "time": f"{hh:02d}:{mm:02d}"}
        rec.update(dict.fromkeys(SCADA_SLOT_COLS))
        for j, metric_key in col_metric.items():
            rec[metric_key] = _to_float(df.iloc[i, j]) if j < df.shape[1] else None
        _blank_scada_dropouts(rec)
        # Some sheets repeat a slot row (2024-11-16 has 12:00 and 23:00 twice,
        # identical values). Keep one row per time: an exact repeat is dropped
        # silently, a repeat with different values keeps the first and says so.
        prev = seen.get(rec["hhmm"])
        if prev is not None:
            if prev != rec:
                print(f"  TimeSeries: slot {rec['time']} appears twice with different values -- keeping the first")
            continue
        seen[rec["hhmm"]] = rec
        records.append(rec)

    return records


def _xls_parse_timeseries(df):
    """
    WIDE view of the TimeSeries sheet: one row per day, each metric exploded
    into 96 columns named ts_<metric>_HHMM (e.g. ts_freq_hz_0000,
    ts_demand_met_mw_1915, ...). Good for daily-level analysis.

    For the long/tidy view (one row per 15-min block -- what Study 2's
    frequency-violation classifier needs), use _xls_parse_timeseries_records()
    directly, or run this script in "long" mode (see build_timeseries_long).
    """
    result = {}
    for rec in _xls_parse_timeseries_records(df):
        hhmm = rec["hhmm"]
        for metric_key, val in rec.items():
            if metric_key in ("hhmm", "time"):
                continue
            result[f"ts_{metric_key}_{hhmm}"] = val
    return result
