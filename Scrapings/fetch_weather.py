"""
fetch_weather.py -- Daily weather for the states that make up nearly all of
India's electricity demand, from Open-Meteo (free for non-commercial use,
CC BY 4.0: https://open-meteo.com/en/terms).

Writes two files:

  Dataset/weather_daily.csv
      What the weather was. One row per state per day from 2018-12-01:
      Open-Meteo's historical archive (ERA5 reanalysis), with the last few
      days, which the archive does not have yet, taken from the forecast API's
      recent past and replaced once the archive catches up (`source` says which).

  Dataset/weather_forecast_d1.csv
      What the weather was forecast to be one day ahead, per state per target
      day. Backfilled from Open-Meteo's previous-runs archive (from 2022; a few
      early stretches are missing there) and appended by each daily run with the
      forecast for tomorrow. The demand model needs this to be tested
      honestly: at forecast time only a forecast of the target day exists, not
      the weather that happened.

One point per state, at its main load centre, for the 23 states that made up
about 98% of energy met in 2026 (see STATES). A single point per state is an
approximation: large states have very different climates within them.

Usage:
    python Scrapings/fetch_weather.py              # daily: refresh recent days, log tomorrow's forecast
    python Scrapings/fetch_weather.py --backfill   # one-off: full history of both files
"""

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
ACTUAL_CSV = REPO_ROOT / "Dataset" / "weather_daily.csv"
FORECAST_CSV = REPO_ROOT / "Dataset" / "weather_forecast_d1.csv"

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"

START = "2018-12-01"
TZ = "Asia/Kolkata"

# state name as in study3_states.csv -> (region, load centre, lat, lon)
STATES = {
    "Maharashtra": ("WR", "Pune", 18.52, 73.86),
    "Gujarat": ("WR", "Ahmedabad", 23.02, 72.57),
    "UP": ("NR", "Lucknow", 26.85, 80.95),
    "Tamil Nadu": ("SR", "Chennai", 13.08, 80.27),
    "Rajasthan": ("NR", "Jaipur", 26.91, 75.79),
    "Karnataka": ("SR", "Bengaluru", 12.97, 77.59),
    "MP": ("WR", "Bhopal", 23.26, 77.41),
    "Telangana": ("SR", "Hyderabad", 17.39, 78.49),
    "Andhra Pradesh": ("SR", "Vijayawada", 16.51, 80.65),
    "Punjab": ("NR", "Ludhiana", 30.90, 75.85),
    "Haryana": ("NR", "Gurugram", 28.46, 77.03),
    "West Bengal": ("ER", "Kolkata", 22.57, 88.36),
    "Bihar": ("ER", "Patna", 25.59, 85.14),
    "Odisha": ("ER", "Bhubaneswar", 20.30, 85.82),
    "Chhattisgarh": ("WR", "Raipur", 21.25, 81.63),
    "Delhi": ("NR", "Delhi", 28.61, 77.21),
    "Kerala": ("SR", "Kochi", 9.93, 76.27),
    "DVC": ("ER", "Dhanbad", 23.80, 86.43),
    "J&K(UT) & Ladakh(UT)": ("NR", "Jammu", 32.73, 74.86),
    "Uttarakhand": ("NR", "Dehradun", 30.32, 78.03),
    "Jharkhand": ("ER", "Ranchi", 23.34, 85.31),
    "Assam": ("NER", "Guwahati", 26.14, 91.74),
    "HP": ("NR", "Shimla", 31.10, 77.17),
}

# Output column -> Open-Meteo daily variable
DAILY_VARS = {
    "tmax_c": "temperature_2m_max",
    "tmean_c": "temperature_2m_mean",
    "tmin_c": "temperature_2m_min",
    "app_tmax_c": "apparent_temperature_max",
    "rh_mean_pct": "relative_humidity_2m_mean",
    "precip_mm": "precipitation_sum",
    "sw_rad_mj": "shortwave_radiation_sum",
    "wind_max_kmh": "wind_speed_10m_max",
}
# Previous-runs archive is hourly only; each daily value is rebuilt from it.
HOURLY_VARS = {
    "temperature_2m": [("tmax_c", "max"), ("tmean_c", "mean"), ("tmin_c", "min")],
    "apparent_temperature": [("app_tmax_c", "max")],
    "relative_humidity_2m": [("rh_mean_pct", "mean")],
    "precipitation": [("precip_mm", "sum")],
    "shortwave_radiation": [("sw_rad_mj", "sum_wh_to_mj")],
    "wind_speed_10m": [("wind_max_kmh", "max")],
}
VALUE_COLS = list(DAILY_VARS)


class RateLimited(RuntimeError):
    """Open-Meteo's free hourly or daily call limit is used up."""


def _get(url: str, params: dict) -> list:
    """GET with retries; Open-Meteo returns a list when several points are asked for.

    Free-tier limits (https://open-meteo.com/en/terms): 600 calls a minute,
    5,000 an hour, 10,000 a day, where a request counts as several calls when
    it covers many points or more than two weeks. A daily run uses well under
    100; the one-off backfill uses about 8,000, so it is resumable (see
    fetch_previous_runs) and stops cleanly when the hourly limit is reached."""
    for attempt in range(4):
        r = requests.get(url, params=params, timeout=120)
        if r.status_code == 429 and ("Hourly" in r.text or "Daily" in r.text):
            raise RateLimited(r.json().get("reason", r.text))
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(30 * (attempt + 1))
            continue
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else [data]
    raise RuntimeError(f"Open-Meteo kept refusing {url} after retries")


def _coords():
    names = list(STATES)
    return names, ",".join(str(STATES[n][2]) for n in names), ",".join(str(STATES[n][3]) for n in names)


def _daily_frame(payload: list, names: list, source: str) -> pd.DataFrame:
    frames = []
    for name, loc in zip(names, payload):
        d = pd.DataFrame({"date": pd.to_datetime(loc["daily"]["time"])})
        for col, var in DAILY_VARS.items():
            d[col] = loc["daily"].get(var)
        d["state"] = name
        frames.append(d)
    out = pd.concat(frames, ignore_index=True)
    out["region"] = out["state"].map(lambda n: STATES[n][0])
    out["source"] = source
    return out


def _hourly_to_daily(payload: list, names: list, suffix: str) -> pd.DataFrame:
    frames = []
    for name, loc in zip(names, payload):
        h = pd.DataFrame({"time": pd.to_datetime(loc["hourly"]["time"])})
        for var in HOURLY_VARS:
            h[var] = loc["hourly"].get(f"{var}{suffix}")
        h["date"] = h["time"].dt.normalize()
        g = h.groupby("date")
        d = pd.DataFrame(index=g.size().index)
        for var, outs in HOURLY_VARS.items():
            for col, how in outs:
                if how == "sum_wh_to_mj":
                    d[col] = g[var].sum(min_count=24) * 0.0036  # W/m2 hourly means -> MJ/m2
                else:
                    d[col] = getattr(g[var], how)()
                # A day with missing hours is not a day: leave it blank.
                d.loc[g[var].count() < 24, col] = None
        d = d.reset_index()
        d["state"] = name
        frames.append(d)
    out = pd.concat(frames, ignore_index=True)
    out["region"] = out["state"].map(lambda n: STATES[n][0])
    return out


def fetch_archive(start: str, end: str) -> pd.DataFrame:
    names, lats, lons = _coords()
    parts = []
    for y0 in pd.date_range(start, end, freq="YS").union([pd.Timestamp(start)]):
        y1 = min(pd.Timestamp(year=y0.year, month=12, day=31), pd.Timestamp(end))
        if y0 > y1:
            continue
        payload = _get(
            ARCHIVE_URL,
            {
                "latitude": lats,
                "longitude": lons,
                "timezone": TZ,
                "start_date": y0.strftime("%Y-%m-%d"),
                "end_date": y1.strftime("%Y-%m-%d"),
                "daily": ",".join(DAILY_VARS.values()),
            },
        )
        parts.append(_daily_frame(payload, names, "archive"))
        time.sleep(2)
    out = pd.concat(parts, ignore_index=True).drop_duplicates(["date", "state"], keep="last")
    # The archive returns blanks for days it does not have yet.
    return out.dropna(subset=["tmax_c"])


def fetch_recent_and_ahead(past_days: int = 10, forecast_days: int = 3) -> pd.DataFrame:
    names, lats, lons = _coords()
    payload = _get(
        FORECAST_URL,
        {
            "latitude": lats,
            "longitude": lons,
            "timezone": TZ,
            "past_days": past_days,
            "forecast_days": forecast_days,
            "daily": ",".join(DAILY_VARS.values()),
        },
    )
    return _daily_frame(payload, names, "forecast_api").dropna(subset=["tmax_c"])


def fetch_previous_runs(start: str, end: str, have: set = frozenset()) -> pd.DataFrame:
    """Day-ahead forecasts by quarter. Quarters whose days are all in `have`
    (target dates already stored) are skipped, so an interrupted backfill
    resumes where it stopped. Returns what it got before any rate limit."""
    names, lats, lons = _coords()
    parts = []
    for m0 in pd.date_range(start, end, freq="QS").union([pd.Timestamp(start)]):
        m1 = min(m0 + pd.offsets.QuarterEnd(0), pd.Timestamp(end))
        if m0 > m1 or set(pd.date_range(m0, m1)) <= have:
            continue
        try:
            payload = _get(
                PREVIOUS_RUNS_URL,
                {
                    "latitude": lats,
                    "longitude": lons,
                    "timezone": TZ,
                    "start_date": m0.strftime("%Y-%m-%d"),
                    "end_date": m1.strftime("%Y-%m-%d"),
                    "hourly": ",".join(f"{v}_previous_day1" for v in HOURLY_VARS),
                },
            )
        except RateLimited as exc:
            print(f"  stopped at {m0.date()}: {exc} Run --backfill again later to resume.", flush=True)
            break
        parts.append(_hourly_to_daily(payload, names, "_previous_day1"))
        print(f"  previous runs {m0.date()} to {m1.date()}", flush=True)
        time.sleep(3)
    if not parts:
        return pd.DataFrame(columns=["target_date", "state", "region"] + VALUE_COLS)
    out = pd.concat(parts, ignore_index=True)
    # A quarter's days with no stored forecast stay out, and so get asked for again
    # on a resume; Open-Meteo's archive has a few such stretches early on.
    return out.dropna(subset=["tmax_c"]).rename(columns={"date": "target_date"})


def _write(df: pd.DataFrame, path: Path, keys: list):
    df = df.sort_values(keys).reset_index(drop=True)
    for c in VALUE_COLS:
        df[c] = df[c].astype(float).round(2)
    df.to_csv(path, index=False, date_format="%Y-%m-%d")
    print(f"wrote {path.relative_to(REPO_ROOT)} ({len(df):,} rows)")


def backfill():
    """Resumable: the archive is fetched only if weather_daily.csv is missing,
    and forecast quarters already stored are skipped."""
    today = pd.Timestamp.now(tz=TZ).normalize().tz_localize(None)
    if not ACTUAL_CSV.exists():
        print("archive ...", flush=True)
        actual = fetch_archive(START, (today - pd.Timedelta(days=1)).strftime("%Y-%m-%d"))
        recent = fetch_recent_and_ahead()
        recent = recent[(recent["date"] < today) & ~recent["date"].isin(actual["date"].unique())]
        _write(pd.concat([actual, recent]), ACTUAL_CSV, ["date", "state"])
    print("previous runs (day-ahead forecasts) ...", flush=True)
    old = pd.read_csv(FORECAST_CSV, parse_dates=["target_date"]) if FORECAST_CSV.exists() else pd.DataFrame()
    have = set(old["target_date"]) if not old.empty else set()
    # Days the archive has no forecast for would be asked for forever; skip
    # quarters that were already tried by marking the whole stored range as had.
    if have:
        have |= set(pd.date_range(min(have), max(have)))
    new = fetch_previous_runs("2022-01-01", (today - pd.Timedelta(days=2)).strftime("%Y-%m-%d"), have)
    if not new.empty:
        _write(pd.concat([old, new]).drop_duplicates(["target_date", "state"]), FORECAST_CSV, ["target_date", "state"])


def daily():
    today = pd.Timestamp.now(tz=TZ).normalize().tz_localize(None)
    actual = pd.read_csv(ACTUAL_CSV, parse_dates=["date"])

    # Recent past: archive where it has caught up, else the forecast API's past days.
    recent_archive = fetch_archive(
        (today - pd.Timedelta(days=14)).strftime("%Y-%m-%d"), (today - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    )
    api = fetch_recent_and_ahead()
    api_past = api[(api["date"] < today) & ~api["date"].isin(recent_archive["date"].unique())]
    fresh = pd.concat([recent_archive, api_past])
    actual = actual[~actual.set_index(["date", "state"]).index.isin(fresh.set_index(["date", "state"]).index)]
    _write(pd.concat([actual, fresh]), ACTUAL_CSV, ["date", "state"])

    # Log tomorrow's forecast: CI runs the day before the demand forecast's target,
    # so this is the forecast the demand model can use, issued one day ahead like
    # the backfilled previous-runs values. A target already logged keeps its first
    # forecast, so a rerun cannot replace it with a later, better-informed one.
    fc = pd.read_csv(FORECAST_CSV, parse_dates=["target_date"]) if FORECAST_CSV.exists() else pd.DataFrame()
    ahead = (
        api[api["date"] == today + pd.Timedelta(days=1)].rename(columns={"date": "target_date"}).drop(columns="source")
    )
    if not fc.empty:
        have = fc.set_index(["target_date", "state"]).index
        ahead = ahead[~ahead.set_index(["target_date", "state"]).index.isin(have)]
    _write(pd.concat([fc, ahead]), FORECAST_CSV, ["target_date", "state"])


def main():
    p = argparse.ArgumentParser(description=__doc__.split("Usage:")[0].strip())
    p.add_argument("--backfill", action="store_true", help="Fetch the full history of both files.")
    args = p.parse_args()
    try:
        backfill() if args.backfill else daily()
    except Exception as exc:  # weather must never stop the daily data update
        print(f"WARNING: weather fetch failed: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
