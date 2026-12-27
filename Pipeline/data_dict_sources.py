"""Where each supporting table comes from."""


# ── Supporting datasets (added 2026-12-23) ─────────────────────────────────────
# file stem -> {column: (unit, source, start, notes)}. Every column of each file
# must be here; write_xlsx stops if one is missing.

OPEN_METEO = "Open-Meteo (open-meteo.com), CC BY 4.0"
CEA = "CEA, National Power Portal (npp.gov.in)"
_WX = {
    "tmax_c": ("degC", "Daily maximum 2 m air temperature."),
    "tmean_c": ("degC", "Daily mean 2 m air temperature."),
    "tmin_c": ("degC", "Daily minimum 2 m air temperature."),
    "app_tmax_c": ("degC", "Daily maximum apparent (feels-like) temperature."),
    "rh_mean_pct": ("%", "Daily mean relative humidity."),
    "precip_mm": ("mm", "Daily precipitation."),
    "sw_rad_mj": ("MJ/m2", "Daily shortwave radiation sum."),
    "wind_max_kmh": ("km/h", "Daily maximum 10 m wind speed."),
    "state": ("", "State, as named in study3_states.csv. One point per state, at its main load centre."),
    "region": ("", "NR / WR / SR / ER / NER."),
}
SUPPORT: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "weather_daily": {
        "date": ("date (YYYY-MM-DD)", OPEN_METEO, "2018-12-01", "Day the weather was observed (IST)."),
        **{c: (u, OPEN_METEO, "2018-12-01", n) for c, (u, n) in _WX.items()},
        "source": (
            "",
            OPEN_METEO,
            "2018-12-01",
            "archive (ERA5-based historical weather) or forecast (the latest days, before the archive has them; replaced once it does).",
        ),
    },
    "weather_forecast_d1": {
        "target_date": (
            "date (YYYY-MM-DD)",
            OPEN_METEO,
            "2022-01-01",
            "Day the forecast is for. Each row is the forecast issued the day before (one day ahead).",
        ),
        **{
            c: (
                u,
                OPEN_METEO,
                "2022-01-01",
                n
                + (
                    " Missing in the early years for some variables."
                    if c not in ("tmax_c", "tmean_c", "tmin_c", "state", "region")
                    else ""
                ),
            )
            for c, (u, n) in _WX.items()
        },
    },
    "cea_outages_daily": {
        "date": ("date (YYYY-MM-DD)", CEA, "2019-01-01", "Report date."),
        "region": ("", CEA, "2019-01-01", "NR / WR / SR / ER / NER where reported, and All for the all-India total."),
        "planned_mw": (
            "MW",
            CEA,
            "2019-01-01",
            "Coal, lignite and nuclear capacity out on planned maintenance (daily generation report, sub-report 10).",
        ),
        "forced_major_mw": ("MW", CEA, "2019-01-01", "Capacity out on forced outage, major causes."),
        "forced_minor_mw": ("MW", CEA, "2019-01-01", "Capacity out on forced outage, minor causes."),
        "other_mw": ("MW", CEA, "2019-01-01", "Capacity out for other reasons."),
    },
    "cea_hydro_daily": {
        "date": ("date (YYYY-MM-DD)", CEA, "2019-01-01", "Report date."),
        "reservoir": ("", CEA, "2019-01-01", "Reservoir name as CEA writes it (sub-report 6). About 31."),
        "state": ("", CEA, "2019-01-01", "State the reservoir is in, as CEA writes it."),
        "frl_m": ("m", CEA, "2019-01-01", "Full reservoir level."),
        "level_m": ("m", CEA, "2019-01-01", "Level on the day."),
        "level_last_year_m": ("m", CEA, "2019-01-01", "Level on the same day last year."),
        "energy_frl_mu": ("MU", CEA, "2019-01-01", "Energy the stored water could generate at full reservoir level."),
        "energy_now_mu": ("MU", CEA, "2019-01-01", "Energy the stored water could generate on the day."),
    },
    "cea_coal_daily": {
        "date": (
            "date (YYYY-MM-DD)",
            CEA,
            "2024-06-05",
            "Report date (daily coal stock report). Earlier days are not on the portal.",
        ),
        "capacity_mw": ("MW", CEA, "2024-06-05", "Capacity of the coal plants covered."),
        "plf_pct": ("%", CEA, "2024-06-05", "Plant load factor."),
        "normative_days": ("days", CEA, "2024-06-05", "Days of stock the norms require, capacity-weighted."),
        "normative_stock_kt": ("thousand tonnes", CEA, "2024-06-05", "Stock the norms require."),
        "stock_pct_normative": ("%", CEA, "2024-06-05", "Actual stock as % of the normative stock."),
        "critical_plants": ("count", CEA, "2024-06-05", "Plants CEA lists as critical (stock well below norm)."),
        "receipt_kt": ("thousand tonnes", CEA, "2024-06-05", "Coal received on the day."),
        "consumption_kt": ("thousand tonnes", CEA, "2024-06-05", "Coal burnt on the day."),
        "stock_indigenous_kt": ("thousand tonnes", CEA, "2024-06-05", "Stock of domestic coal."),
        "stock_import_kt": ("thousand tonnes", CEA, "2024-06-05", "Stock of imported coal."),
        "stock_total_kt": ("thousand tonnes", CEA, "2024-06-05", "Total stock (indigenous + import)."),
    },
    "cea_coal_monthly": {
        "month": (
            "YYYY-MM",
            CEA,
            "2023-04",
            "Month of CEA's monthly coal statement (the all-India line). Earlier months are not published.",
        ),
        "capacity_mw": ("MW", CEA, "2023-04", "Installed capacity of the coal plants covered."),
        "receipt_kt": ("thousand tonnes", CEA, "2023-04", "Coal received in the month, all sources."),
        "import_kt": ("thousand tonnes", CEA, "2023-04", "Imported coal received in the month."),
        "consumption_kt": ("thousand tonnes", CEA, "2023-04", "Coal burnt in the month."),
        "closing_stock_kt": ("thousand tonnes", CEA, "2023-04", "Stock at the end of the month."),
        "days_of_stock": (
            "days",
            "derived",
            "2023-04",
            "closing_stock_kt divided by the month's average daily consumption.",
        ),
    },
    "gridindia_forecast_error_daily": {
        "file": ("", "Grid-India (grid-india.in)", "2023-10-01", "Path of the source PDF on grid-india.in."),
        "date": ("date (YYYY-MM-DD)", "Grid-India (grid-india.in)", "2023-10-01", "Day the forecast was for."),
        "measure": (
            "",
            "Grid-India (grid-india.in)",
            "2023-10-01",
            "What the demand errors measure: peak (error on the day's peak, up to 2026-01-13) or demand_met (mean absolute error over the day's blocks, from 2026-01-14).",
        ),
        "da_demand_err_pct": (
            "%",
            "Grid-India (grid-india.in)",
            "2023-10-01",
            "NLDC's day-ahead all-India demand forecast error, as published.",
        ),
        "rt_demand_err_pct": (
            "%",
            "Grid-India (grid-india.in)",
            "2023-10-01",
            "Real-time (intraday) demand forecast error.",
        ),
        "da_energy_err_pct": ("%", "Grid-India (grid-india.in)", "2023-10-01", "Day-ahead energy forecast error."),
        "rt_energy_err_pct": ("%", "Grid-India (grid-india.in)", "2023-10-01", "Real-time energy forecast error."),
    },
}
