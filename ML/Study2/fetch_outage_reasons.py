"""
fetch_outage_reasons.py -- why each coal, lignite and nuclear unit was out, by
day, for coal_return.py (added 2026-12-24).

The Central Electricity Authority's daily maintenance report (sub-report 10 on
https://npp.gov.in/publishedReports) lists every unit that is out, its size and a
reason. This keeps one row per day: GW out by kind of reason, 1 June to
22 December of 2023 to 2026. Kinds, first match wins:

    long_out     out for more than a year already
    saving_coal  "conservation of main fuel"
    no_coal      coal or fuel shortage, or no supply agreement
    spare        reserve shutdown, standby, low schedule, low system demand:
                 able to run, not called
    planned      anything else in the planned column
    broken       everything else

Two more columns, both already counted above: `mundra`, Tata's imported-coal plant
at Mundra out for any reason (shut July 2025 to March 2026 but listed as broken
down, then ordered to run from April 2026), and `spare_imported`, the part of
`spare` at plants built for imported coal.

Each file is about 66 KB. Days already in the output are skipped. A day whose
units do not add up to the report's own total within 3% is not kept.

Usage:
    python ML/Study2/fetch_outage_reasons.py              # about 40 minutes for all days
    python ML/Study2/fetch_outage_reasons.py --folder X   # read files already saved as X/2025-06-01.xls
"""

import argparse
import io
import re
import time
from pathlib import Path

import pandas as pd
import requests
import urllib3

OUT = Path(__file__).resolve().parent / "outage_reasons_daily.csv"
URL = "https://npp.gov.in/public-reports/cea/daily/dgr/{:%d-%m-%Y}/dgr10-{:%Y-%m-%d}.xls"
DAYS = [d for y in (2023, 2024, 2025, 2026) for d in pd.date_range(f"{y}-06-01", f"{y}-12-22")]
KINDS = ["long_out", "saving_coal", "no_coal", "spare", "planned", "broken"]
SAVING = re.compile(r"CONSERVATION")
NO_COAL = re.compile(
    r"(?:SHORTAGE|WANT|LACK|NON.?AVAILABILITY|LOW STOCK) OF (?:COAL|FUEL|LIGNITE)|(?:COAL|FUEL|LIGNITE) (?:SHORTAGE|STOCK|NOT AVAILABLE|SUPPLY)"
)
MUNDRA = re.compile(r"MUNDRA UM")
IMPORTED = re.compile(
    r"MUNDRA|UDUPI|SALAYA|RATNAGIRI|TORANGALLU|ITPCL|MUTHIARA|TROMBAY|SIMHAPURI|THAMMINAPATNAM|MEENAKSHI"
)  # our own list, the official one could not be opened
SPARE = re.compile(r"RESERVE SHUT|\bRSD\b|STANDBY|STAND BY|LOW SCHED|LOW SYSTEM|LOW DEMAND|NO DEMAND")


def kind(reason, planned, days_out):
    if days_out > 365:
        return "long_out"
    for name, pattern in (("saving_coal", SAVING), ("no_coal", NO_COAL), ("spare", SPARE)):
        if pattern.search(reason):
            return name
    return "planned" if planned else "broken"


def units(x):
    """One row per unit from a report sheet, and the report's all-India total in MW."""
    h = next(i for i in range(15) if str(x.iat[i, 0]).startswith("State/System"))
    find = lambda p: next(j for j in range(x.shape[1]) if re.search(p, str(x.iat[h, j]), re.I))
    c = {
        k: find(p)
        for k, p in {
            "plant": "^Power Station",
            "unit": "^Unit",
            "planned": "^Planned",
            "major": "Major",
            "minor": "Minor",
            "other": "^Others",
            "start": "Time of Maint",
            "reason": "^Reason",
        }.items()
    }
    rows, total = [], None
    for r in x.iloc[h + 1 :].itertuples(index=False):
        mw = pd.to_numeric(
            pd.Series([r[c[k]] for k in ("planned", "major", "minor", "other")]).astype(str).str.replace(",", ""),
            errors="coerce",
        )
        if str(r[0]).strip() == "Total":
            total = mw.sum()
        elif pd.notna(r[c["unit"]]) and mw.notna().any() and not str(r[0]).strip().isdigit():
            row = {
                "state": str(r[0]).strip(),
                "plant": " ".join(str(r[c["plant"]]).upper().split()),
                "unit": str(r[c["unit"]]),
                "start": str(r[c["start"]]),
                "planned": mw.iloc[0] > 0,
                "mw": mw.sum(),
                "reason": str(r[c["reason"]]).upper(),
            }
            last = rows[-1] if rows else {}
            if all(last.get(k) == row[k] for k in ("state", "unit", "start", "mw")) and row["start"] != "nan":
                last["reason"] += " " + row["reason"]  # one unit split over a page break
            else:
                rows.append(row)
    return pd.DataFrame(rows), total


def summary(x, day):
    """GW out by kind for one day, or an error if the units do not match the report's total."""
    u, total = units(x)
    if total is None or abs(u["mw"].sum() - total) > 0.03 * total:
        raise ValueError(f"units add up to {u['mw'].sum():.0f} MW, report says {total}")
    out = (pd.Timestamp(day) - pd.to_datetime(u["start"], format="%d/%m/%Y %H:%M", errors="coerce")).dt.days.fillna(0)
    u["kind"] = [kind(*v) for v in zip(u["reason"], u["planned"], out)]
    g = u.groupby("kind")["mw"].sum().reindex(KINDS, fill_value=0) / 1000
    g["mundra"] = u.loc[u["plant"].str.contains(MUNDRA), "mw"].sum() / 1000
    g["spare_imported"] = u.loc[(u["kind"] == "spare") & u["plant"].str.contains(IMPORTED), "mw"].sum() / 1000
    return {"date": f"{pd.Timestamp(day):%Y-%m-%d}", **g.round(3).to_dict(), "total": round(total / 1000, 3)}


def main():
    p = argparse.ArgumentParser(description="CEA outage reasons by day")
    p.add_argument("--folder", type=Path, help="read saved files instead of the portal")
    folder = p.parse_args().folder
    urllib3.disable_warnings()  # the portal's certificate chain is incomplete, as in Scrapings/fetch_cea.py
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (Grid-Sentinel research scraper)"
    rows = pd.read_csv(OUT).to_dict("records") if OUT.exists() else []
    have = {r["date"] for r in rows}
    for d in DAYS:
        if f"{d:%Y-%m-%d}" in have:
            continue
        try:
            if folder:
                f = folder / f"{d:%Y-%m-%d}.xls"
                if not f.exists():
                    print(d.date(), "no file")
                    continue
                raw = f.read_bytes()
            else:
                r = s.get(URL.format(d, d), timeout=60, verify=False)
                time.sleep(0.6)
                if r.status_code in (403, 429):
                    print("the portal refused; stopping")
                    break
                raw = r.content
            rows.append(summary(pd.read_excel(io.BytesIO(raw), header=None), d))
        except (ValueError, StopIteration, requests.RequestException) as e:
            print(d.date(), "not kept:", e)
    pd.DataFrame(rows).sort_values("date").to_csv(OUT, index=False)
    print(len(rows), "days in", OUT.name)


if __name__ == "__main__":
    main()
