"""Reading the grid operator's daily PSP report (PDF and XLS): the parts every parser shares."""

from datetime import datetime

import pandas as pd

REGIONS = ["NR", "WR", "SR", "ER", "NER"]
COUNTRIES = ["bhutan", "nepal", "bangladesh"]


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _to_float(val):
    if val is None:
        return None
    try:
        import pandas as pd

        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    s = str(val).strip().replace(",", "").replace("----------", "")
    if s.lower() == "nan" or s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_date_str(raw):
    """Try several date formats; return datetime.date or None."""
    raw = str(raw).strip()
    for fmt in ["%d-%b-%y", "%d-%b-%Y", "%d %b %y", "%d %b %Y", "%d/%m/%Y", "%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"]:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def _pdf_frequency(tables):
    result = {}
    for t in tables:
        if not t:
            continue
        header_idx = None
        for i, row in enumerate(t):
            if any(str(c or "").strip() == "FVI" for c in row):
                header_idx = i
                break
        if header_idx is None:
            continue
        for row in t[header_idx + 1 :]:
            if "allindia" in str(row[0] or "").strip().lower().replace(" ", ""):
                result["freq_fvi"] = _to_float(row[1]) if len(row) > 1 else None
                result["freq_pct_below_497"] = _to_float(row[2]) if len(row) > 2 else None
                result["freq_pct_497_498"] = _to_float(row[3]) if len(row) > 3 else None
                result["freq_pct_498_499"] = _to_float(row[4]) if len(row) > 4 else None
                result["freq_pct_below_499"] = _to_float(row[5]) if len(row) > 5 else None
                result["freq_pct_499_5005"] = _to_float(row[6]) if len(row) > 6 else None
                result["freq_pct_above_5005"] = _to_float(row[7]) if len(row) > 7 else None
                break
        if result:
            break
    return result


def _pdf_generation(tables):
    result = {}
    source_map = {
        "coal": "gen_coal_mu",
        "lignite": "gen_lignite_mu",
        "hydro": "gen_hydro_mu",
        "nuclear": "gen_nuclear_mu",
        "gas": "gen_gas_mu",
        "res": "gen_res_mu",
        "total": "gen_total_mu",
    }
    for t in tables:
        if not t:
            continue
        headers = [str(c or "").strip().lower() for c in t[0]]
        ai_col = next(
            (
                i
                for i, h in enumerate(headers)
                if "all india" in h or "all\nindia" in h or "allindia" in h.replace(" ", "")
            ),
            None,
        )
        if ai_col is None:
            continue
        row_labels = [str(r[0] or "").lower() for r in t[1:]]
        if not any("coal" in l for l in row_labels):
            continue
        for row in t[1:]:
            label = str(row[0] or "").strip().lower()
            val = _to_float(row[ai_col]) if ai_col < len(row) else None
            for key, col_name in source_map.items():
                if label.startswith(key):
                    result[col_name] = val
                    break
        if "gen_coal_mu" in result:
            break

    for t in tables:
        if not t:
            continue
        for row in t:
            label = str(row[0] or "").strip().lower().replace(" ", "")
            val = _to_float(row[-1]) if row else None
            if "shareofres" in label:
                result["share_res_pct"] = val
            elif "shareofnon" in label:
                result["share_nonfossil_pct"] = val
    return result


def _pdf_outage(tables):
    """
    Extract regional outage breakdown (Central + State rows × NR/WR/SR/ER/NER/Total).
    Also retains legacy total-only keys for backward compat.
    """
    result = {}
    for t in tables:
        if not t:
            continue
        row_labels = [str(r[0] or "").strip().lower().replace(" ", "") for r in t]
        has_central = any(l.startswith("centralsector") for l in row_labels)
        has_state = any(l.startswith("statesector") for l in row_labels)
        if not (has_central and has_state):
            continue

        headers = [str(c or "").strip() for c in t[0]]
        # Build region column map
        reg_cols = {}
        for r in REGIONS + ["Total", "TOTAL"]:
            if r in headers:
                reg_cols[r] = headers.index(r)

        for row in t:
            label = str(row[0] or "").strip().lower().replace(" ", "")
            if label.startswith("centralsector"):
                prefix = "outage_central"
            elif label.startswith("statesector"):
                prefix = "outage_state"
            elif label == "total":
                prefix = "outage_total"
            else:
                continue
            for r, i in reg_cols.items():
                col_key = r.lower() if r not in ("Total", "TOTAL") else "total"
                result[f"{prefix}_{col_key}_mw"] = _to_float(row[i]) if i < len(row) else None

        if result:
            break
    return result


def _pdf_regional_ie(tables):
    """
    Extract Schedule, Actual, OD/UD rows from the regional IE section.
    """
    result = {}
    for t in tables:
        if not t:
            continue
        headers = [str(c or "").strip() for c in t[0]]
        if "NR" not in headers or "WR" not in headers:
            continue
        col_idx = {r: headers.index(r) for r in REGIONS + ["TOTAL", "Total"] if r in headers}

        for row in t[1:]:
            label = str(row[0] or "").strip().lower()
            if "schedule" in label:
                prefix = "ie_schedule"
            elif "actual" in label:
                prefix = "ie_actual"
            elif "o/d" in label or "od" in label:
                prefix = "ie_odud"
            else:
                continue
            for r, i in col_idx.items():
                col_key = r.lower() if r not in ("TOTAL", "Total") else "total"
                result[f"{prefix}_{col_key}_mu"] = _to_float(row[i]) if i < len(row) else None

        if any(k.startswith("ie_") for k in result):
            break
    return result


def _pdf_transnational(tables):
    result = {}
    for t in tables:
        if not t:
            continue
        headers_lower = [str(c or "").strip().lower() for c in t[0]]
        if "bhutan" not in headers_lower:
            continue
        for row in t[1:]:
            label = str(row[0] or "").strip().lower()
            if "actual" in label:
                for country in COUNTRIES:
                    try:
                        i = headers_lower.index(country)
                        result[f"trans_{country}_mu"] = _to_float(row[i])
                    except (ValueError, IndexError):
                        pass
                break
        if result:
            break
    return result


def _pdf_diversity(tables):
    """Extract the two diversity factor rows (Regional + State)."""
    result = {}
    for t in tables:
        if not t:
            continue
        for row in t:
            label = str(row[0] or "").strip().lower().replace(" ", "")
            # Diversity factors are often in a single-column-ish table
            # Look for the numeric value in col 1 or the last non-None cell
            vals = [_to_float(c) for c in row if _to_float(c) is not None]
            if not vals:
                continue
            val = vals[0]
            if "regional" in label and "diversity" not in label and val is None:
                continue
            if "basedonregional" in label:
                result["diversity_regional"] = val
            elif "basedonstate" in label:
                result["diversity_state"] = val
            elif "allindiademanddiversityfactor" in label and val is not None:
                # Older format (pre-2020) has a single combined factor only;
                # per the report's own formula it is the regional-based one.
                result.setdefault("diversity_regional", val)
        if result:
            break
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# ── XLS PARSERS ───────────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


def _xls_read_sheet(filepath, sheet):
    return pd.read_excel(filepath, sheet_name=sheet, engine="xlrd", header=None)


def _xls_find_date(df):
    """
    Scan for 'Date of Reporting' and return the data date (previous day).
    'Date of Reporting' is the publication date; the data covers the day before.
    """
    from datetime import timedelta

    for _, row in df.iterrows():
        for j, cell in enumerate(row):
            if isinstance(cell, str) and "date of reporting" in cell.lower():
                for k in range(j + 1, len(row)):
                    val = row.iloc[k]
                    if pd.isna(val):
                        continue
                    d = _parse_date_str(str(val))
                    if d:
                        return d - timedelta(days=1)
    return None


def _xls_col_map(df, row_idx):
    """
    Given a header row index, return {label_str: col_idx} for REGIONS + TOTAL/All India.
    """
    col_map = {}
    for j, cell in enumerate(df.iloc[row_idx]):
        s = str(cell).strip() if not pd.isna(cell) else ""
        if s in REGIONS or s in ("TOTAL", "Total", "All India", "All\nIndia"):
            col_map[s] = j
    return col_map


def _xls_parse_crossborder(df):
    """
    Parse the CrossBorder sheet (present from FY2024 onwards).
    Extracts total export/import/net per country from the TOTAL column (col 12).
    Returns dict with keys: xb_export_*, xb_import_*, xb_net_*
    """
    result = {}
    country_map = {
        "bhutan": "bhutan",
        "nepal": "nepal",
        "bangladesh": "bangladesh",
        "myanmar": "myanmar",
    }

    # TOTAL is the last column in the CrossBorder sheet (col 12)
    total_col = df.shape[1] - 1

    # Identify section blocks
    sections = {}
    for i, row in df.iterrows():
        lbl = " ".join(str(v).lower() for v in row if not pd.isna(v))
        if "export from india" in lbl:
            sections["export"] = i
        elif "import by india" in lbl:
            sections["import"] = i
        elif "net from india" in lbl:
            sections["net"] = i

    # Bound each section's scan window so it stops before the NEXT section
    # starts. Without this, a country row from a later section (e.g. Import)
    # gets picked up while still scanning the earlier section (e.g. Export),
    # silently overwriting the correct value.
    starts_sorted = sorted(sections.values())
    section_end = {}
    for name, start in sections.items():
        later_starts = [s for s in starts_sorted if s > start]
        section_end[name] = min(later_starts) if later_starts else len(df)

    for section_name, section_start in sections.items():
        end = section_end[section_name]
        for i in range(section_start, end):
            row_label = str(df.iloc[i, 0]).strip().lower() if not pd.isna(df.iloc[i, 0]) else ""
            for country_key, country_name in country_map.items():
                if row_label == country_key:
                    result[f"xb_{section_name}_{country_name}_mu"] = _to_float(df.iloc[i, total_col])
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# ── SOURCE-ERROR RECONCILIATION ───────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════

# NLDC's own reports sometimes print a "Share of RES" / "Share of Non-fossil" row
# that disagrees with the sourcewise generation table right above it (stale share
# rows in the 2022 PDFs; formula cells with outdated cached values in the XLS era,
# e.g. 12.03.24 prints 96.76% RES). The gen rows sum to their Total on those days,
# so the share is recomputed from them when the printed value is off by more than
# SHARE_TOL_PP. Verified 2026-11-08 against the raw files, see
# Pipeline/docs/parse_psp_pdf_xls_notes.md.
SHARE_TOL_PP = 1.0

# FVI (frequency variation index) is a small dimensionless number (all other days
# 2018-2026 are below 0.43). 02.03.2021 prints 49.215 in the FVI cell, a frequency
# in Hz typed into the wrong column. Anything outside [0, FVI_MAX] cannot be an FVI
# and is nulled rather than shipped. Pipeline/validate.py enforces the same bound.
FVI_MAX = 5.0


def _reconcile_daily(row):
    """Fix known source-side inconsistencies in a parsed daily row, in place."""
    if not row:
        return row
    tag = row.get("date", "?")

    def num(key):
        v = row.get(key)
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        return None if v != v else v

    total = num("gen_total_mu")
    if total and total > 0:
        res, hyd, nuc = num("gen_res_mu"), num("gen_hydro_mu"), num("gen_nuclear_mu")
        targets = []
        if res is not None:
            targets.append(("share_res_pct", res / total * 100))
            if hyd is not None and nuc is not None:
                targets.append(("share_nonfossil_pct", (hyd + nuc + res) / total * 100))
        for key, calc in targets:
            printed = num(key)
            if printed is None or abs(printed - calc) > SHARE_TOL_PP:
                row[key] = round(calc, 2)
                if printed is not None:
                    print(f"  {tag}: {key} {printed} disagrees with gen table, recomputed {round(calc, 2)}")

    fvi = num("freq_fvi")
    if fvi is not None and not (0 <= fvi <= FVI_MAX):
        print(f"  {tag}: freq_fvi {fvi} outside [0, {FVI_MAX}], nulled (source typo)")
        row["freq_fvi"] = None

    # 24.03.2020 (report of 25.03.20) prints 0 as every region's maximum demand
    # while energy was met as usual: a source error, nulled (added 2026-12-23).
    energy = num("energy_met_total_mu")
    if energy and energy > 0 and num("max_demand_met_total_mw") == 0:
        print(f"  {tag}: max_demand_met_* printed as 0 with {energy} MU met, nulled (source error)")
        for r in ("nr", "wr", "sr", "er", "ner", "total"):
            row[f"max_demand_met_{r}_mw"] = None
    return row
