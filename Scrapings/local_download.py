"""
local_download.py -- Run locally (on Windows) to download today's PSP file and
push it to the repo. GitHub Actions will then parse and update the CSVs.

Also fetches Grid-India's daily forecast error reports
(fetch_gridindia_forecast.py, added here 2026-12-23): GitHub's runners cannot
reach grid-india.in's API, so this PC is the only place that file is updated.

Usage:
    python Scrapings/local_download.py                    # today + yesterday
    python Scrapings/local_download.py --date 2026-06-19  # specific file date
"""

import argparse
import logging
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from download_psp_new import download_range, stem, scrape_cdn_index, fetch_bytes, NEW_CDN_START

FILE2_RAW = REPO_ROOT / "Dataset" / "Raw" / "File2_Raw"
FILE3_RAW = REPO_ROOT / "Dataset" / "Raw" / "File3_Raw"
LOG_FILE  = REPO_ROOT / "logs" / "download.log"


def setup_logging():
    # Only StreamHandler here. run_download.bat redirects stdout >> logs\download.log,
    # which captures both these log lines and the print() calls from download_psp_new.py.
    # A FileHandler would duplicate every line when run via the bat file.
    LOG_FILE.parent.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def git(*args):
    subprocess.run(["git", "-C", str(REPO_ROOT), *args], check=True)


def main():
    setup_logging()
    log = logging.getLogger(__name__)
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="File date to download (YYYY-MM-DD). Default: today and yesterday.")
    args = parser.parse_args()

    LOOKBACK_DAYS = 7  # check up to this many days back for missed downloads
                       # (today + 6 previous days) to cover source publish lag

    if args.date:
        file_dates = [date.fromisoformat(args.date)]
    else:
        today = date.today()
        file_dates = [today - timedelta(i) for i in range(LOOKBACK_DAYS)]

    FILE2_RAW.mkdir(exist_ok=True)
    FILE3_RAW.mkdir(exist_ok=True)

    new_files = []

    for file_date in file_dates:
        s = stem(file_date)

        # Already downloaded -- skip this day but keep checking older ones
        existing = list(FILE3_RAW.glob(f"{s}_NLDC_PSP*"))
        if existing:
            log.info(f"Already have {existing[0].name} -- skipping.")
            continue

        # Only scrape the FY that contains this date -- much faster
        year = file_date.year if file_date.month >= 4 else file_date.year - 1
        fy = f"{year}-{str(year + 1)[-2:]}"
        log.info(f"Downloading {s} (FY {fy} only)...")
        download_range(file_date, file_date, FILE3_RAW, fy_years=[fy])

        result = list(FILE3_RAW.glob(f"{s}_NLDC_PSP*"))
        if result:
            raw_file = result[0]
            dest2 = FILE2_RAW / raw_file.name
            if not dest2.exists():
                shutil.copy2(raw_file, dest2)
                log.info(f"Copied to Dataset/Raw/File2_Raw: {raw_file.name}")
            new_files.append(raw_file.name)

    # Grid-India's own forecast error. A failure here must not stop the raw push.
    err_csv = "Dataset/gridindia_forecast_error_daily.csv"
    try:
        from fetch_gridindia_forecast import update as update_gridindia
        update_gridindia(False)
    except Exception as exc:
        log.warning(f"Grid-India forecast error fetch failed: {exc}")

    git("add", "Dataset/Raw/File2_Raw/", "Dataset/Raw/File3_Raw/", err_csv)
    staged = subprocess.run(["git", "-C", str(REPO_ROOT), "diff", "--cached", "--name-only"],
                            capture_output=True, text=True).stdout.split()
    if not new_files and err_csv not in staged:
        log.info("No new files downloaded -- nothing to push.")
        return
    if not new_files:
        new_files = ["Grid-India forecast error rows"]

    # Commit and push so GitHub Actions picks it up for parsing
    status = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "status", "--porcelain"],
        capture_output=True, text=True
    ).stdout.strip()

    if not status:
        log.info("Nothing new to commit.")
        return

    git("commit", "-m", f"chore: add raw PSP file(s) {', '.join(new_files)}")
    # The GitHub Actions bot commits parsed CSVs back to main after every run,
    # so the remote is usually AHEAD of this local clone. Without this rebase the
    # push is rejected as a non-fast-forward ("Updates were rejected... fetch first").
    # Rebase our new commit on top of the remote, then push. --autostash tucks
    # away any stray uncommitted changes (e.g. an edited script) so the rebase
    # can't fail with "cannot pull with rebase: You have unstaged changes".
    git("pull", "--rebase", "--autostash", "origin", "main")
    git("push")
    log.info("Pushed to GitHub -- Actions will parse and update CSVs shortly.")


if __name__ == "__main__":
    main()
