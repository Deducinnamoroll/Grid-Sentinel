"""
fetch_gridindia_forecast.py -- How accurate Grid-India's own all-India demand
forecast is, so our forecast can be compared with the grid operator's.

  Dataset/gridindia_forecast_error_daily.csv
      NLDC's daily note under IEGC 2023 clause 31.2(i)
      (https://grid-india.in/en/operations/demand-forecast-error-daily), one
      PDF per day from October 2023: the absolute error of its day-ahead and
      real-time forecasts for that day, for demand and energy consumption (%).
      Up to 2026-01-13 the demand figure is the error on the day's peak
      (`measure` = peak), the same quantity our model forecasts; from
      2026-01-14 it is a MAPE over the day's time blocks (`measure` =
      demand_met), which is not comparable with a peak error.

Grid-India also publishes week-ahead forecasts as chart PDFs. They were tried
and left out (2026-12-23): 178 of 252 files had no readable figures (the
chart's labels are images or incomplete), and the only issue date is the
upload time, which for many files is months after the week (re-uploads).

Files are listed through the site's own API (webapi.grid-india.in), the same
calls its pages make. The site's certificate chain is incomplete, so requests
are made with verification off, as in download_psp_new.py.

Usage:
    python Scrapings/fetch_gridindia_forecast.py              # this and last financial year, new files only
    python Scrapings/fetch_gridindia_forecast.py --all        # every financial year listed
"""

import argparse
import io
import re
import time
import warnings
from pathlib import Path

import pandas as pd
import pdfplumber
import requests
import urllib3

warnings.filterwarnings("ignore")
urllib3.disable_warnings()

REPO_ROOT = Path(__file__).resolve().parent.parent
ERR_CSV = REPO_ROOT / "Dataset" / "gridindia_forecast_error_daily.csv"
API = "https://webapi.grid-india.in/api/v1"
CDN = "https://webcdn.grid-india.in/"

S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Grid-Sentinel research scraper)"
S.verify = False


def _post(path: str, body: dict) -> list:
    for attempt in range(3):
        try:
            r = S.post(f"{API}/{path}", json={"_source": "grdw", **body}, timeout=60)
            r.raise_for_status()
            return r.json().get("retData") or []
        except requests.RequestException:
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Grid-India API did not answer: {path} {body}")


def list_files(file_type: str, all_years: bool) -> list:
    years = [p["PeriodYear"] for p in _post("file/get-period", {"_fileType": file_type})]
    if not all_years:
        years = years[:2]
    files = []
    for fy in years:
        files += _post("file", {"_type": file_type, "_fileDate": fy, "_month": "00"})
    return files


def _pdf_text(path: str) -> tuple:
    r = S.get(CDN + path, timeout=120)
    if r.status_code == 404:
        raise FileNotFoundError("listed by the site but not on its file server")
    r.raise_for_status()
    with pdfplumber.open(io.BytesIO(r.content)) as pdf:
        return "\n".join((p.extract_text() or "") for p in pdf.pages), [
            t for p in pdf.pages for t in p.extract_tables()
        ]


def parse_error_note(text: str) -> dict:
    """'For Date : 13-Nov-2026' ... 'Demand Met 2.9% 0.5%' 'Energy Consumption 3.0% 0.0%'.

    Older notes (to 2026-01-13) give 'Peak demand' instead of 'Demand Met':
    the error on the day's peak, the same quantity our model forecasts. The
    newer 'Demand Met' figure is a MAPE over all of the day's time blocks.
    `measure` records which one a row holds; they are not comparable."""
    d = re.search(r"For Date\s*:\s*(\d{1,2}-[A-Za-z]{3}-\d{4})", text)
    dm = re.search(r"(Peak demand|Demand Met)\s+(-?[\d.]+)\s*%\s+(-?[\d.]+)\s*%", text, re.I)
    en = re.search(r"Energy Consumption\s+(-?[\d.]+)\s*%\s+(-?[\d.]+)\s*%", text)
    if not (d and dm):
        raise ValueError("date or demand-met line not found")
    return {
        "date": pd.to_datetime(d.group(1), format="%d-%b-%Y").strftime("%Y-%m-%d"),
        "measure": "peak" if dm.group(1).lower().startswith("peak") else "demand_met",
        "da_demand_err_pct": float(dm.group(2)),
        "rt_demand_err_pct": float(dm.group(3)),
        "da_energy_err_pct": float(en.group(1)) if en else None,
        "rt_energy_err_pct": float(en.group(2)) if en else None,
    }


def update(all_years: bool):
    old = pd.read_csv(ERR_CSV) if ERR_CSV.exists() else pd.DataFrame(columns=["file"])
    done = set(old["file"])
    files = [f for f in list_files("DEMAND_FORECAST_ERROR_DAILY", all_years) if f["FilePath"] not in done]
    rows, bad = [], []
    for n, f in enumerate(files, 1):
        try:
            text, _ = _pdf_text(f["FilePath"])
            rows.append({**parse_error_note(text), "file": f["FilePath"]})
        except Exception as exc:
            bad.append(f"{f['Title_']}: {exc}")
        if n % 50 == 0:
            print(f"  forecast error: {n}/{len(files)}", flush=True)
        time.sleep(0.5)
    if rows:
        df = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
        df = df.sort_values("date").drop_duplicates("date", keep="last")
        df.to_csv(ERR_CSV, index=False)
    print(f"forecast error: {len(rows)} new row(s) from {len(files)} new file(s), {len(bad)} unreadable")
    for b in bad[:10]:
        print(f"  UNREADABLE {b}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("Usage:")[0].strip())
    p.add_argument("--all", action="store_true", help="Every financial year the site lists.")
    update(p.parse_args().all)


if __name__ == "__main__":
    main()
