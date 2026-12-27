"""Read the PDF edition of the daily report for the national daily table."""

import re
from pathlib import Path

from psp_common import (
    REGIONS,
    _parse_date_str,
    _pdf_diversity,
    _pdf_frequency,
    _pdf_generation,
    _pdf_outage,
    _pdf_regional_ie,
    _pdf_transnational,
    _to_float,
)

# ═══════════════════════════════════════════════════════════════════════════════
# ── PDF PARSERS ───────────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


def _pdf_extract_date(pdf):
    """
    Extract the data date from a PSP PDF.

    Source: Subject line only -- "Sub: Daily PSP Report for the date DD.MM.YYYY"
    This directly names the date the data covers, unlike 'Date of Reporting'
    which is the next day (when the report was published).

    Falls back to 'Date of Reporting' minus one day only if the subject
    line is absent (the report's data always covers the previous day).
    """
    # ── 1. Subject line: "for the date DD.MM.YYYY" ──────────────────────────
    sub_re = re.compile(
        r"for\s+the\s+date\s+(\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4})",
        re.IGNORECASE,
    )
    for page in pdf.pages[:2]:
        text = page.extract_text() or ""
        m = sub_re.search(text)
        if m:
            d = _parse_date_str(m.group(1))
            if d:
                return d

    # ── 2. Fallback (older PDFs without a subject line): 'Date of Reporting'
    #       is the publication date; the data covers the PREVIOUS day (-1).
    #       Space-stripped so it also works on concatenated-text PDFs. ───────
    from datetime import timedelta

    dor_re = re.compile(
        r"dateofreporting[:\s]*([0-9]{1,2}[-./][a-z0-9]{2,4}[-./][0-9]{2,4})",
        re.IGNORECASE,
    )
    for page in pdf.pages[:2]:
        text = (page.extract_text() or "").replace(" ", "").lower()
        m = dor_re.search(text)
        if m:
            d = _parse_date_str(m.group(1))
            if d:
                return d - timedelta(days=1)

    return None


def _pdf_regional_summary(tables):
    result = {}
    target = None
    for t in tables:
        if not t or len(t) < 2:
            continue
        headers = [str(c or "").strip() for c in t[0]]
        if "NR" in headers and "WR" in headers:
            target = t
            break
    if target is None:
        return result

    headers = [str(c or "").strip() for c in target[0]]
    col_idx = {r: headers.index(r) for r in REGIONS + ["Total", "TOTAL"] if r in headers}

    for row in target[1:]:
        if not row or row[0] is None:
            continue
        # Space-stripped so matching also works on the concatenated-text PDFs
        # (some 2019-2021 reports render without spaces between words).
        label = str(row[0]).strip().lower().replace(" ", "")
        if not label:
            continue

        def get(r):
            i = col_idx.get(r)
            return _to_float(row[i]) if i is not None and i < len(row) else None

        # Shortage first: NLDC's "Shoratge (MW) during Evening Peak hr" (sic) also
        # contains "eveningpeak" and overwrote the demand row (2026-11-23 PDF).
        if ("shortage" in label or "shoratge" in label) and "peak" in label:
            for r in col_idx:
                result[f"peak_shortage_{r.lower()}_mw"] = get(r)
        elif "eveningpeak" in label or "(at1900" in label or "(at19:00" in label:
            for r in col_idx:
                result[f"evening_peak_demand_{r.lower()}_mw"] = get(r)
        elif "energymet" in label and "shortage" not in label:
            for r in col_idx:
                result[f"energy_met_{r.lower()}_mu"] = get(r)
        elif "hydrogen" in label:
            for r in col_idx:
                result[f"hydro_gen_{r.lower()}_mu"] = get(r)
        elif "windgen" in label:
            for r in col_idx:
                result[f"wind_gen_{r.lower()}_mu"] = get(r)
        elif "solargen" in label:
            for r in col_idx:
                result[f"solar_gen_{r.lower()}_mu"] = get(r)
        elif "energyshortage" in label:
            for r in col_idx:
                result[f"energy_shortage_{r.lower()}_mu"] = get(r)
        elif (
            ("maximumdemandmet" in label or "demandmetduring" in label)
            and not label.startswith("time")
            and "hour" not in label
        ):
            for r in col_idx:
                result[f"max_demand_met_{r.lower()}_mw"] = get(r)

    return result


def _pdf_gen_outage_text_fallback(pdf):
    """
    Last-resort fallback for Section F (Generation Outage) / Section G
    (Sourcewise generation) when pdfplumber's extract_tables() misses them
    entirely -- observed on 2021-era PDFs where these sections render with
    no visible gridlines, so no table is detected at all, even though
    extract_text() still returns the section as normal whitespace-delimited
    rows. Also recovers cases where a table IS detected but the "All India"
    header cell renders as a stray non-text value such as "0" (observed on
    some 2019 PDFs -- e.g. 29/30.03.19), since this works from extract_text()
    directly, bypassing table detection's column-header matching altogether.

    Row labels vary in whether they retain internal spaces across report eras
    (e.g. "Gas, Naptha & Diesel" vs "Gas,Naptha&Diesel"), so labels are matched
    by stripping everything but letters; data columns are matched positionally
    from the numbers found on the line, since a trailing %Share column is
    present in some report eras and absent in others.
    """
    result = {}
    full_text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    lines = full_text.split("\n")

    def _letters_only(s):
        return re.sub(r"[^a-z]", "", s.lower())

    outage_map = {"centralsector": "outage_central", "statesector": "outage_state", "total": "outage_total"}
    gen_map = {
        "coal": "gen_coal_mu",
        "lignite": "gen_lignite_mu",
        "hydro": "gen_hydro_mu",
        "nuclear": "gen_nuclear_mu",
        "gas": "gen_gas_mu",
        "res": "gen_res_mu",
        "total": "gen_total_mu",
    }

    f_idx = next((i for i, l in enumerate(lines) if _letters_only(l).startswith("fgenerationoutage")), None)
    if f_idx is not None:
        for line in lines[f_idx + 1 : f_idx + 6]:
            label = _letters_only(line)
            prefix = next((v for k, v in outage_map.items() if label.startswith(k)), None)
            if prefix is None:
                continue
            nums = re.findall(r"-?\d+\.?\d*", line)
            if len(nums) < 6:
                continue
            for region, val in zip(REGIONS + ["total"], nums[:6]):
                key = region.lower() if region != "total" else "total"
                result.setdefault(f"{prefix}_{key}_mw", float(val))

    g_idx = next((i for i, l in enumerate(lines) if _letters_only(l).startswith("gsourcewisegeneration")), None)
    if g_idx is not None:
        for line in lines[g_idx + 1 : g_idx + 9]:
            label = _letters_only(line)
            col_name = next((v for k, v in gen_map.items() if label.startswith(k)), None)
            if col_name is None:
                continue
            nums = re.findall(r"-?\d+\.?\d*", line)
            if len(nums) < 6:
                continue
            result.setdefault(col_name, float(nums[5]))

    return result


def parse_pdf(filepath):
    """Parse a single PSP PDF -> dict of daily features."""
    import pdfplumber

    with pdfplumber.open(filepath) as pdf:
        date = _pdf_extract_date(pdf)
        if date is None:
            print(f"  WARNING: could not extract date from {Path(filepath).name}")
            return None

        tables = pdf.pages[1].extract_tables() if len(pdf.pages) > 1 else []

        row = {"date": date}
        _section_parsers = (
            _pdf_regional_summary,
            _pdf_frequency,
            _pdf_generation,
            _pdf_outage,
            _pdf_regional_ie,
            _pdf_transnational,
            _pdf_diversity,
        )
        for _fn in _section_parsers:
            row.update(_fn(tables))

        # Fallback: PDF layouts vary -- a given section (A, frequency,
        # generation, outage, diversity ...) may sit on a page other than
        # page[1], or render without spaces. If ANY major block came back
        # empty, re-scan ALL pages and fill only the still-missing keys.
        # This pass never overwrites a value already parsed from page[1].
        if any(
            row.get(k) is None
            for k in (
                "evening_peak_demand_total_mw",
                "max_demand_met_total_mw",
                "freq_fvi",
                "gen_coal_mu",
                "diversity_regional",
                "outage_total_total_mw",
            )
        ):
            all_tables = [t for pg in pdf.pages for t in (pg.extract_tables() or [])]
            for _fn in _section_parsers:
                for _k, _v in _fn(all_tables).items():
                    if row.get(_k) is None:
                        row[_k] = _v

        # Text-based last resort: some PDFs never produce a detected table for
        # Section F/G at all (2021-era, no visible gridlines), or produce one
        # with a corrupted "All India" header cell (some 2019-era files) --
        # both bypass the table-based parsers above entirely.
        if row.get("gen_coal_mu") is None or row.get("outage_total_total_mw") is None:
            for _k, _v in _pdf_gen_outage_text_fallback(pdf).items():
                if row.get(_k) is None:
                    row[_k] = _v

    return row
