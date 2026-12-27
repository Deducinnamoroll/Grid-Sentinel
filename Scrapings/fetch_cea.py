"""
fetch_cea.py -- Daily reports from the Central Electricity Authority (CEA) on
the National Power Portal (https://npp.gov.in/publishedReports): what was out
of service, how full the hydro reservoirs were, and how much coal the power
stations held.

Writes three datasets, one row per day (and per region or reservoir):

  Dataset/cea_outages_daily.csv   Sub-report 10: coal, lignite and nuclear
                                  capacity out on planned, forced (major,
                                  minor) and other maintenance, MW, per region
                                  and all-India. From 2019.
  Dataset/cea_hydro_daily.csv     Sub-report 6: level and stored energy of each
                                  major hydro reservoir. From 2019.
  Dataset/cea_coal_daily.csv      Daily coal stock report: all-India coal stock
                                  at power stations against the normative
                                  requirement, critical plants, receipt and
                                  consumption. The portal keeps these only from
                                  mid-2024 (earlier dates return 404).
  Dataset/cea_coal_monthly.csv    Monthly coal statement (added 2026-12-23):
                                  all-India receipt, consumption and closing
                                  stock for the month, and days of stock at
                                  that month's burn rate. From April 2023, the
                                  first month the portal and CEA's own archive
                                  keep; nothing public covers 2022.

Files are read by header text, not column position: CEA inserted blank
columns in later years, so positions moved. A day the portal does not have is
skipped, not guessed.

Usage:
    python Scrapings/fetch_cea.py                         # daily: the last 10 days, any that are missing
    python Scrapings/fetch_cea.py --from 2019-01-01       # backfill (resumable: skips stored days)
    python Scrapings/fetch_cea.py --only coal_monthly     # just the monthly coal statements
"""

import argparse
import io
import re
import time
import warnings
from pathlib import Path

import pandas as pd
import requests
import urllib3

warnings.filterwarnings("ignore")
urllib3.disable_warnings()

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = {
    "outages": REPO_ROOT / "Dataset" / "cea_outages_daily.csv",
    "hydro": REPO_ROOT / "Dataset" / "cea_hydro_daily.csv",
    "coal": REPO_ROOT / "Dataset" / "cea_coal_daily.csv",
}
BASE = "https://npp.gov.in/public-reports/cea/daily"
URLS = {
    "outages": BASE + "/dgr/{dmy}/dgr10-{ymd}.xls",
    "hydro": BASE + "/dgr/{dmy}/dgr6-{ymd}.xls",
    "coal": BASE + "/fuel/{dmy}/dailyCoal1-{ymd}.xls",
}
FIRST_DAY = {"outages": "2019-01-01", "hydro": "2019-01-01", "coal": "2024-01-01"}
MONTHLY_CSV = REPO_ROOT / "Dataset" / "cea_coal_monthly.csv"
MONTHLY_URL = "https://npp.gov.in/public-reports/cea/monthly/fuel/{y}/{MON}/monthCoal1-{y}-{Mon}.pdf"
FIRST_MONTH = "2023-04"
REGIONS = {"Northern": "NR", "Western": "WR", "Southern": "SR", "Eastern": "ER", "North Eastern": "NER"}

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0 (Grid-Sentinel research scraper)"


def _num(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip().replace(",", "").rstrip("%")
    try:
        return float(s)
    except ValueError:
        return None


def _header_row(x: pd.DataFrame, first_cell: str) -> int:
    for i in range(min(15, len(x))):
        if str(x.iat[i, 0]).strip().lower().startswith(first_cell.lower()):
            return i
    raise ValueError(f"no header row starting with {first_cell!r}")


def _col(x: pd.DataFrame, row: int, pattern: str, after: int = -1) -> int:
    for j in range(x.shape[1]):
        if j > after and re.search(pattern, str(x.iat[row, j]), re.I):
            return j
    raise ValueError(f"no column matching {pattern!r}")


def parse_outages(x: pd.DataFrame, day) -> list:
    h = _header_row(x, "State/System")
    cols = {
        "planned_mw": _col(x, h, r"^Planned"),
        "forced_major_mw": _col(x, h, r"Forced.*Major"),
        "forced_minor_mw": _col(x, h, r"Forced.*Minor"),
        "other_mw": _col(x, h, r"^Others"),
    }
    rows = []
    for i in range(h + 1, len(x)):
        label = str(x.iat[i, 0]).strip()
        m = re.fullmatch(r"Total(?:\s+(.+))?", label)
        if not m:
            continue
        region = "All" if m.group(1) is None else REGIONS.get(m.group(1).strip())
        if region is None:
            continue
        rows.append({"date": day, "region": region, **{k: _num(x.iat[i, j]) for k, j in cols.items()}})
    if not any(r["region"] == "All" for r in rows):
        raise ValueError("no all-India total row")
    return rows


def parse_hydro(x: pd.DataFrame, day) -> list:
    h = _header_row(x, "Reservoir")
    c = {
        "state": _col(x, h, r"^State"),
        "frl_m": _col(x, h, r"^Full Reservoir Level"),
        "level_m": _col(x, h, r"^Present Reservoir Level"),
        "level_last_year_m": _col(x, h, r"Same Day Last Year"),
        "energy_frl_mu": _col(x, h, r"Energy Content At FRL"),
        "energy_now_mu": _col(x, h, r"Energy Content At Present"),
    }
    rows = []
    for i in range(h + 3, len(x)):  # header, units row, column-number row
        name = str(x.iat[i, 0]).strip()
        if not name or name == "nan" or name.lower().startswith(("note", "remark", "report", "total")):
            continue
        r = {"date": day, "reservoir": name, "state": str(x.iat[i, c["state"]]).strip()}
        r.update({k: _num(x.iat[i, j]) for k, j in c.items() if k != "state"})
        if r["frl_m"] is not None:
            rows.append(r)
    if len(rows) < 10:
        raise ValueError(f"only {len(rows)} reservoirs parsed")
    return rows


def _spans(x: pd.DataFrame, row: int) -> list:
    """(start, end) column spans of each header cell in `row`: a merged
    header's value can sit a column or two right of where its text is."""
    starts = [j for j in range(x.shape[1]) if str(x.iat[row, j]).strip() not in ("", "nan")]
    return list(zip(starts, starts[1:] + [x.shape[1]]))


def _first_number(x: pd.DataFrame, i: int, span) -> float:
    for j in range(*span):
        v = _num(x.iat[i, j])
        if v is not None:
            return v
    return None


def parse_coal(x: pd.DataFrame, day) -> list:
    h = _header_row(x, "Sl. No")
    spans = {start: span for start, span in [(s[0], s) for s in _spans(x, h)]}
    c = {
        "capacity_mw": _col(x, h, r"^Capacity"),
        "plf_pct": _col(x, h, r"PLF"),
        "normative_days": _col(x, h, r"Normative Stock Reqd.*Days"),
        "normative_stock_kt": _col(x, h, r"Normative Stock Reqd.*Tonnes"),
        "stock_pct_normative": _col(x, h, r"% of Actual Stock"),
        "critical_plants": _col(x, h, r"^Critical"),
        "receipt_kt": _col(x, h, r"^Receipt"),
        "consumption_kt": _col(x, h, r"^Consumption"),
    }
    stock = spans[_col(x, h, r"^Actual Stock")]
    name_col = _col(x, h, r"Name of Thermal")
    for i in range(h + 2, len(x)):
        if not str(x.iat[i, name_col]).strip().lower().startswith("grand total"):
            continue
        row = {"date": day, **{k: _first_number(x, i, spans[j]) for k, j in c.items()}}
        # Indigenous, import and total, in that order, inside the stock span.
        nums = [v for v in (_num(x.iat[i, j]) for j in range(*stock)) if v is not None]
        if len(nums) != 3 or abs(nums[0] + nums[1] - nums[2]) > 1:
            raise ValueError(f"coal stock cells do not add up: {nums}")
        row.update(stock_indigenous_kt=nums[0], stock_import_kt=nums[1], stock_total_kt=nums[2])
        return [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in row.items()}]
    raise ValueError("no Grand Total row")


PARSERS = {"outages": parse_outages, "hydro": parse_hydro, "coal": parse_coal}


def fetch_day(kind: str, day: pd.Timestamp):
    """Parsed rows for one report and day; [] if the portal has no file;
    raises if a file exists but cannot be read (a layout change to look at)."""
    url = URLS[kind].format(dmy=day.strftime("%d-%m-%Y"), ymd=day.strftime("%Y-%m-%d"))
    for attempt in range(3):
        try:
            r = SESSION.get(url, timeout=60, verify=False)
            break
        except requests.RequestException:
            time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError(f"could not reach {url}")
    if r.status_code == 404 or "html" in r.headers.get("content-type", ""):
        return []
    r.raise_for_status()
    x = pd.read_excel(io.BytesIO(r.content), header=None)
    return PARSERS[kind](x, day.strftime("%Y-%m-%d"))


def update(kind: str, start: pd.Timestamp, end: pd.Timestamp, pause: float = 0.5) -> int:
    path = OUT[kind]
    old = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["date"])
    have = set(old["date"].astype(str))
    new, failed = [], []
    days = [
        d for d in pd.date_range(max(start, pd.Timestamp(FIRST_DAY[kind])), end) if d.strftime("%Y-%m-%d") not in have
    ]
    for n, day in enumerate(days, 1):
        try:
            new.extend(fetch_day(kind, day))
        except Exception as exc:  # one bad file must not stop the rest
            failed.append(f"{day.date()}: {exc}")
        if n % 100 == 0:
            print(f"  {kind}: {n}/{len(days)} days", flush=True)
            _save(path, old, new)  # checkpoint, so a long backfill can resume
        time.sleep(pause)
    _save(path, old, new)
    added = len({r["date"] for r in new})
    print(f"{kind}: {added} new day(s), {len(failed)} unreadable")
    for f in failed[:10]:
        print(f"  UNREADABLE {f}")
    return len(failed)


def _save(path: Path, old: pd.DataFrame, new: list):
    if not new:
        return
    df = pd.concat([old, pd.DataFrame(new)], ignore_index=True)
    keys = [c for c in ("date", "region", "reservoir") if c in df.columns]
    df = df.drop_duplicates(keys, keep="last").sort_values(keys)
    df.to_csv(path, index=False)


def parse_monthly_coal(text: str, month: pd.Period) -> dict:
    """The statement's 'Total ALL INDIA' line, in thousand tonnes. Two layouts:
    from 2024, 10 numbers (capacity, receipt from CIL, SCCL, captive,
    e-auction, import, others, total receipt, consumption, closing stock);
    in 2023, 15 (capacity, allocation, opening stock, the same seven receipt
    columns, % of allocation received, consumption of domestic, imported and
    total coal, closing stock)."""
    m = re.search(r"Total ALL INDIA((?:\s+(?:[\d.]+|NA))+)", text)
    if not m:
        raise ValueError("no 'Total ALL INDIA' line")
    v = [float(x) if x != "NA" else float("nan") for x in m.group(1).split()]
    if len(v) == 10:
        sources, receipt, consumption, closing = v[1:7], v[7], v[8], v[9]
    elif len(v) == 15:
        sources, receipt, consumption, closing = v[3:9], v[9], v[13], v[14]
    else:
        raise ValueError(f"unexpected layout: {len(v)} numbers on the all-India line")
    if abs(sum(sources) - receipt) > 2:
        raise ValueError(f"receipt sources {sum(sources):.1f} do not add up to the total {receipt:.1f}")
    return {
        "month": str(month),
        "capacity_mw": v[0],
        "receipt_kt": receipt,
        "import_kt": sources[4],
        "consumption_kt": consumption,
        "closing_stock_kt": closing,
        "days_of_stock": round(closing / (consumption / month.days_in_month), 2),
    }


def update_monthly_coal() -> int:
    import pdfplumber

    old = pd.read_csv(MONTHLY_CSV) if MONTHLY_CSV.exists() else pd.DataFrame(columns=["month"])
    have = set(old["month"].astype(str))
    last = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).to_period("M") - 1
    new, failed = [], []
    for month in pd.period_range(FIRST_MONTH, last, freq="M"):
        if str(month) in have:
            continue
        url = MONTHLY_URL.format(y=month.year, MON=month.strftime("%b").upper(), Mon=month.strftime("%b"))
        try:
            r = SESSION.get(url, timeout=60, verify=False)
            if r.status_code == 404 or "html" in r.headers.get("content-type", ""):
                continue
            r.raise_for_status()
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                text = "\n".join(pg.extract_text() or "" for pg in pdf.pages)
            new.append(parse_monthly_coal(text, month))
        except Exception as exc:
            failed.append(f"{month}: {exc}")
        time.sleep(0.5)
    if new:
        pd.concat([old, pd.DataFrame(new)], ignore_index=True).sort_values("month").to_csv(MONTHLY_CSV, index=False)
    print(f"coal monthly: {len(new)} new month(s), {len(failed)} unreadable")
    for f in failed[:10]:
        print(f"  UNREADABLE {f}")
    return len(failed)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("Usage:")[0].strip())
    p.add_argument("--from", dest="start", help="Backfill from this day (YYYY-MM-DD).")
    p.add_argument("--only", choices=list(PARSERS) + ["coal_monthly"], help="Just one of the reports.")
    args = p.parse_args()
    today = pd.Timestamp.now(tz="Asia/Kolkata").normalize().tz_localize(None)
    start = pd.Timestamp(args.start) if args.start else today - pd.Timedelta(days=10)
    kinds = [args.only] if args.only else list(PARSERS) + ["coal_monthly"]
    failures = sum(
        update_monthly_coal() if k == "coal_monthly" else update(k, start, today - pd.Timedelta(days=1)) for k in kinds
    )
    # Unreadable files are reported, not fatal: CEA data must never block the
    # NLDC update in the same workflow.
    if failures:
        print(f"WARNING: {failures} CEA file(s) could not be read")


if __name__ == "__main__":
    main()
