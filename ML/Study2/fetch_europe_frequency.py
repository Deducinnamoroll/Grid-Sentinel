"""
fetch_europe_frequency.py -- Continental Europe's grid frequency, for
hour_boundary_europe.py (added 2026-12-23).

One day in every 8 from 2024-11-04 to 2026-12-22 (98 days, so each weekday
comes up equally often), from the Energy-Charts API of Fraunhofer ISE:
1-second readings from Freiburg, CC BY 4.0, attribution energy-charts.info.
Each day is about 6.4 MB; only four numbers per quarter-hour are kept:

    instant      the reading at the quarter-hour
    minute       mean of the minute that starts there
    block_after  mean of the 15 minutes that start there
    block_before mean of the 15 minutes that end there (in the same day)

The API allows 2 requests a minute, so a full run takes 50 to 90 minutes. Days
already in the output are skipped, so a stopped run can be started again.

Usage:
    python ML/Study2/fetch_europe_frequency.py
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent / "europe_frequency_15min.csv"
URL = "https://api.energy-charts.info/v2/frequency?region=DE-Freiburg&start={0}&end={0}"
DAYS = pd.date_range("2024-11-04", "2026-12-22", freq="8D")
PAUSE = 31  # seconds between requests


def quarter_hours(payload):
    """The four numbers per quarter-hour from one day's API response."""
    d = payload["data"]
    s = pd.Series(
        [r["values"]["frequency"] for r in d], dtype=float, index=pd.to_datetime([r["timestamp"] for r in d], utc=True)
    )
    s = s[~s.index.duplicated()].sort_index()
    s = s.where((s > 48.5) & (s < 51.5))
    full = lambda f, n: s.resample(f).mean().where(s.resample(f).count() >= 0.8 * n)
    block = full("15min", 900)
    out = pd.DataFrame(
        {
            "instant": s.reindex(block.index),
            "minute": full("1min", 60).reindex(block.index),
            "block_after": block,
            "block_before": block.shift(1),
        }
    )
    return out.round(5).rename_axis("utc").reset_index()


def main():
    done = set(pd.read_csv(OUT)["day"]) if OUT.exists() else set()
    for day in (d.strftime("%Y-%m-%d") for d in DAYS):
        if day in done:
            continue
        for attempt in range(4):
            wait = PAUSE
            try:
                req = urllib.request.Request(URL.format(day), headers={"User-Agent": "python-urllib"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    q = quarter_hours(json.load(r))
                q.insert(0, "day", day)
                q.to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
                print(day, len(q), "quarter-hours", int(q["instant"].notna().sum()), "readings", flush=True)
                break
            except urllib.error.HTTPError as e:
                after = e.headers.get("Retry-After", "")
                wait = max(PAUSE, int(after) if after.isdigit() else 60)
                print(day, "HTTP", e.code, "waiting", wait, flush=True)
            except (OSError, ValueError, KeyError) as e:
                print(day, type(e).__name__, e, flush=True)
            time.sleep(wait)
        else:
            print(day, "given up", flush=True)
            continue
        time.sleep(PAUSE)
    print("done", flush=True)


if __name__ == "__main__":
    main()
