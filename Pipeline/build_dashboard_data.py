"""Build the per-tab data files the Phase 5 dashboard (dashboard/) consumes.

The dashboard is a static React app with no backend, it fetches JSON
directly from the browser. study1_hourly.csv (36MB), study2_scada.csv
(10MB slim, 70MB once re-joined with study1_daily) and study3_states.csv are
far too large to fetch client-side just to show a monthly trend or a single day's timeline, so this script precomputes
the small aggregates each tab actually needs. Each tab gets its own JSON
file, fetched only when that tab is first opened, so the Overview tab never
pays for the Models tab's 15-min risk history. Re-run whenever the source
datasets update (wired into daily_scrape.yml).

Output: dashboard/public/data/<tab>.json, one file per dashboard tab:
  overview.json     -- latest two days of the slim daily columns (Live Grid
                        Status + generation mix), the full 2019-present
                        demand/RES-share history, and the Era 1 monthly ramp
                        and Era 2 corridor-correlation tables (Historical
                        Explorer), the records board and a plain-English
                        summary of the latest day (dashboard_insights.py).
  states.json       -- study3_states.csv: latest-day snapshot, a 365-day
                        summary per entity (the India map's metrics), and a
                        monthly per-entity history (the trend picker).
  flows.json        -- inter-regional corridor nets (ir_*, 2023 on) and
                        cross-border exchange (xb_*, mid-2023 on): daily nets,
                        latest-day detail and monthly import/export.
  renewables.json   -- monthly solar/wind/hydro generation and RES share
                        since 2019, yearly totals, regional split, and the
                        monthly-average 15-min "duck curve" from SCADA.
  reliability.json  -- daily frequency-band compliance, FVI, forced outages
                        and shortage since 2019, plus monthly regional
                        breakdowns, a per-year summary and the stress
                        calendar (dashboard_insights.py).
  models.json       -- Study 1 forecast log, Study 2 risk log (grouped by
                        day as arrays, about 4x smaller than records), live
                        calibration of the risk models, the Era 3 EDA
                        findings and freshly retrained feature importance.

Every file carries "asOf" (the latest date it covers). Long series are
"columnar" ({"date": [...], "x": [...]}) rather than row records, which
roughly halves their size; the frontend zips them back into rows.
"""

import json

# study2_scada.csv is stored slim; load_study2() re-joins study1_daily's columns
# (Pipeline/docs/study2_io_notes.md). This file sits next to study2_io.py, so the
# script's own directory is already on sys.path.
from dashboard_common import LEGACY_FILE, OUT_DIR, REPO_ROOT, STUDY2_DIR, _load_daily, _load_module
from dashboard_insights import build_day_summary, build_records, build_stress_calendar
from day_views import build_day_files, build_drawal, build_peak_timing
from forecast_views import build_models, build_state_forecast
from reliability_views import build_regions, build_reliability
from scada_findings import _load_study2_base_df
from supply_views import STATE_RENAME, _is_state, build_flows, build_overview, build_renewables, build_states

__all__ = [
    "STATE_RENAME",
    "_is_state",
]


def _write(name, payload):
    path = OUT_DIR / f"{name}.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"), allow_nan=False)
    print(f"wrote {path.relative_to(REPO_ROOT)} ({path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    study2_f = _load_module("study2_features", STUDY2_DIR / "features.py")
    era3_df = _load_study2_base_df(study2_f)
    daily = _load_daily()

    records = build_records(daily)
    _write(
        "overview",
        {
            **build_overview(daily),
            "dayIndex": build_day_files(era3_df),
            "records": records,
            "summary": build_day_summary(daily, era3_df, records),
        },
    )
    _write("states", {**build_states(), "regions": build_regions(daily), "stateForecast": build_state_forecast()})
    _write("flows", build_flows(daily))
    _write("renewables", {**build_renewables(daily, era3_df), "peakTiming": build_peak_timing(daily, era3_df)})
    _write(
        "reliability",
        {**build_reliability(daily), "drawal": build_drawal(daily), "calendar": build_stress_calendar(daily)},
    )
    _write("models", build_models(era3_df, study2_f))

    if LEGACY_FILE.exists():
        LEGACY_FILE.unlink()
        print(f"removed legacy {LEGACY_FILE.relative_to(REPO_ROOT)}")
