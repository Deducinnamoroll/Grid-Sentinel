"""Read the PDF edition of the daily report for the table with the 15-minute SCADA sheet."""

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


def _pdf_extract_date(pdf):
    from datetime import timedelta

    # ── 1. Subject line: "for the date DD.MM.YYYY" -- explicit data date, no offset needed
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

    # ── 2. "Date of Reporting" -- publication date; data is from the previous day
    text2 = (pdf.pages[1].extract_text() or "") if len(pdf.pages) > 1 else ""
    m = re.search(r"Date of Reporting\s+(\d{1,2}[-\s]\w{3}[-\s]\d{2,4})", text2)
    if m:
        d = _parse_date_str(m.group(1))
        if d:
            return d - timedelta(days=1)

    # ── 3. Fallback: any date pattern on page 2, then page 1 -- subtract 1 day
    m = re.search(r"\b(\d{1,2}-\w{3}-\d{2,4})\b", text2)
    if m:
        d = _parse_date_str(m.group(1))
        if d:
            return d - timedelta(days=1)
    text1 = pdf.pages[0].extract_text() or ""
    m = re.search(r"\b(\d{1,2}-\w{3}-\d{2,4})\b", text1)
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
        elif "time" in label and "maximumdemandmet" in label:
            for r in col_idx:
                i = col_idx.get(r)
                v = row[i] if i is not None and i < len(row) else None
                result[f"time_max_demand_met_{r.lower()}"] = str(v).strip() if v is not None else None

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

    return row
