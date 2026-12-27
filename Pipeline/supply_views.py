"""The overview, states, flows and renewables tabs."""

import numpy as np
import pandas as pd
from dashboard_common import (
    CORRIDORS,
    DATASET_DIR,
    REGIONS,
    STUDY1_DAILY_SLIM_COLS,
    XB_COUNTRIES,
    _fnum,
    clean_records,
    columnar,
)
from scada_findings import build_era1_monthly, build_era2_corridor_corr


def _monthly_mean(df, cols):
    """Monthly mean of each column (a per-day average, so the current, still
    partial month is directly comparable to complete ones)."""
    m = df.set_index("date")[cols].resample("MS").mean().reset_index()
    m["month"] = m["date"].dt.strftime("%Y-%m")
    return m.drop(columns="date")[["month"] + cols]


# --- Overview ---------------------------------------------------------------


def build_overview(daily):
    slim = daily[STUDY1_DAILY_SLIM_COLS].copy()
    slim["date"] = slim["date"].dt.strftime("%Y-%m-%d")
    hist = daily[["date", "max_demand_met_total_mw", "share_res_pct"]].copy()
    hist["date"] = hist["date"].dt.strftime("%Y-%m-%d")
    hist.columns = ["date", "demand", "res"]
    return {
        "asOf": slim["date"].iloc[-1],
        "latest": clean_records(slim.tail(2)),
        "history": columnar(hist, {"demand": 0, "res": 2}),
        "era1Monthly": build_era1_monthly(),
        "era2CorridorCorr": build_era2_corridor_corr(),
    }


# --- States -----------------------------------------------------------------

# study3 labels -> display names. DD and DNH were separate rows until the
# 2022-06 merger into one DNHDDPDCL utility; summing the two older rows into
# the merged name keeps a single continuous series for the merged UT.
STATE_RENAME = {
    "HP": "Himachal Pradesh",
    "MP": "Madhya Pradesh",
    "UP": "Uttar Pradesh",
    "J&K(UT) & Ladakh(UT)": "J&K and Ladakh",
    "DD": "DNH and DD",
    "DNH": "DNH and DD",
    "DNHDDPDCL": "DNH and DD",
}
# Rows that are grid entities, not states/UTs: no polygon on the map, listed
# separately in the UI.
NON_STATE_PREFIXES = ("Bulk Consumer_", "Railways_")
NON_STATE_NAMES = {"DVC", "AMNSIL", "BALCO", "Essar steel", "RIL JAMNAGAR", "Hindustan Zinc", "Welspun"}


def _is_state(name):
    return not (name in NON_STATE_NAMES or name.startswith(NON_STATE_PREFIXES))


def build_states():
    df = pd.read_csv(DATASET_DIR / "study3_states.csv", parse_dates=["date"])
    df["state"] = df["state"].replace(STATE_RENAME)
    num = ["max_demand_met_mw", "shortage_max_demand_mw", "energy_met_mu", "energy_shortage_mu"]
    # Summing the pre-merger DD and DNH peaks overstates the merged peak a
    # little (they peak at different times), but it is the closest proxy and
    # only touches pre-2022-06 history of one small UT.
    df = df.groupby(["date", "region", "state"], as_index=False)[num].sum(min_count=1)

    latest_date = df["date"].max()
    latest = df[df["date"] == latest_date].sort_values("max_demand_met_mw", ascending=False)

    # Last 365 days vs the 365 before: the map's metrics.
    w1 = df[df["date"] > latest_date - pd.Timedelta(days=365)]
    w0 = df[(df["date"] <= latest_date - pd.Timedelta(days=365)) & (df["date"] > latest_date - pd.Timedelta(days=730))]
    g1 = w1.groupby("state").agg(
        region=("region", "last"),
        peak_mw=("max_demand_met_mw", "max"),
        energy_mu=("energy_met_mu", "sum"),
        shortage_mu=("energy_shortage_mu", "sum"),
        shortage_days=("energy_shortage_mu", lambda x: int((x > 0).sum())),
        days=("date", "nunique"),
    )
    g0 = w0.groupby("state").agg(energy_prev_mu=("energy_met_mu", "sum"), days_prev=("date", "nunique"))
    summary = g1.join(g0, how="left")
    # Only compare like with like: both windows must be (nearly) complete,
    # otherwise an entity that started reporting mid-window shows fake growth.
    ok = (summary["days"] >= 360) & (summary["days_prev"] >= 360) & (summary["energy_prev_mu"] > 0)
    summary["growth_pct"] = np.where(ok, (summary["energy_mu"] / summary["energy_prev_mu"] - 1) * 100, np.nan)
    summary = summary.reset_index().sort_values("energy_mu", ascending=False)

    latest_by_state = latest.set_index("state")
    entities = []
    for r in summary.itertuples():
        lat = latest_by_state.loc[r.state] if r.state in latest_by_state.index else None
        entities.append(
            {
                "name": r.state,
                "region": r.region,
                "isState": _is_state(r.state),
                "peakMw": _fnum(r.peak_mw, 0),
                "energyMu": _fnum(r.energy_mu, 1),
                "shortageMu": _fnum(r.shortage_mu, 2),
                "shortageDays": int(r.shortage_days),
                "growthPct": _fnum(r.growth_pct, 2),
                "latestDemandMw": _fnum(lat["max_demand_met_mw"], 0) if lat is not None else None,
                "latestShortageMw": _fnum(lat["shortage_max_demand_mw"], 0) if lat is not None else None,
            }
        )

    # Monthly history per entity: peak demand (max), avg daily energy and
    # avg daily shortage (per-day averages so a partial month isn't a dip).
    df["month"] = df["date"].dt.to_period("M")
    months = pd.period_range(df["month"].min(), df["month"].max(), freq="M")
    monthly = df.groupby(["state", "month"]).agg(
        peak=("max_demand_met_mw", "max"),
        energy=("energy_met_mu", "mean"),
        shortage=("energy_shortage_mu", "mean"),
    )
    history = {}
    for state, g in monthly.groupby(level=0):
        g = g.droplevel(0).reindex(months)
        history[state] = columnar(g.reset_index(drop=True), {"peak": 0, "energy": 2, "shortage": 3})

    totals = {
        "totalDemand": float(latest["max_demand_met_mw"].sum()),
        "totalShortage": float(latest["shortage_max_demand_mw"].sum()),
        "stateCount": int(len(latest)),
        "statesWithShortage": int((latest["shortage_max_demand_mw"] > 0).sum()),
    }
    return {
        "asOf": latest_date.strftime("%Y-%m-%d"),
        "totals": totals,
        "entities": entities,
        "months": [str(m) for m in months],
        "history": history,
    }


# --- Power flows ------------------------------------------------------------


def _latest_detail(daily, keys, cols_for):
    """Latest day that has any of the given columns, as import/export/net
    per key. cols_for(key) -> [import_col, export_col, net_col]."""
    all_cols = [c for k in keys for c in cols_for(k)]
    rows = daily.dropna(subset=all_cols, how="all")
    if rows.empty:
        return None
    row = rows.iloc[-1]
    items = []
    for k in keys:
        imp, exp, net = cols_for(k)
        items.append({"key": k, "import": _fnum(row[imp]), "export": _fnum(row[exp]), "net": _fnum(row[net])})
    return {"date": row["date"].strftime("%Y-%m-%d"), "items": items}


def build_flows(daily):
    ir_net = [f"ir_{c}_net_mu" for c in CORRIDORS]
    xb_net = [f"xb_net_{c}_mu" for c in XB_COUNTRIES]
    sub = daily[daily["date"] >= "2023-01-01"][["date"] + ir_net + xb_net].copy()
    sub = sub.dropna(subset=ir_net + xb_net, how="all")
    sub.columns = ["date"] + CORRIDORS + XB_COUNTRIES
    sub["date"] = sub["date"].dt.strftime("%Y-%m-%d")

    ir_latest = _latest_detail(daily, CORRIDORS, lambda k: [f"ir_{k}_import_mu", f"ir_{k}_export_mu", f"ir_{k}_net_mu"])
    xb_latest = _latest_detail(
        daily, XB_COUNTRIES, lambda k: [f"xb_import_{k}_mu", f"xb_export_{k}_mu", f"xb_net_{k}_mu"]
    )

    xb_cols = [f"xb_{d}_{c}_mu" for c in XB_COUNTRIES for d in ("import", "export")]
    xb_daily = daily.dropna(subset=xb_cols, how="all")
    xb_monthly = _monthly_mean(xb_daily, xb_cols)
    xb_monthly.columns = ["month"] + [c[len("xb_") : -len("_mu")] for c in xb_cols]

    ir_daily = daily.dropna(subset=ir_net, how="all")
    ir_monthly = _monthly_mean(ir_daily, ir_net)
    ir_monthly.columns = ["month"] + CORRIDORS

    return {
        "asOf": sub["date"].iloc[-1],
        "daily": columnar(sub, {**{c: 1 for c in CORRIDORS}, **{c: 2 for c in XB_COUNTRIES}}),
        "irMonthly": columnar(ir_monthly, {c: 1 for c in CORRIDORS}),
        "xbMonthly": columnar(xb_monthly, {c: 2 for c in xb_monthly.columns if c != "month"}),
        "irLatest": ir_latest,
        "xbLatest": xb_latest,
    }


# --- Renewables -------------------------------------------------------------


def build_renewables(daily, era3_df):
    cols = [
        "solar_gen_total_mu",
        "wind_gen_total_mu",
        "hydro_gen_total_mu",
        "gen_res_mu",
        "gen_total_mu",
        "share_res_pct",
        "share_nonfossil_pct",
    ]
    monthly = _monthly_mean(daily, cols)
    monthly.columns = ["month", "solar", "wind", "hydro", "res", "total", "resShare", "nonFossilShare"]

    yearly = (
        daily.assign(year=daily["date"].dt.year)
        .groupby("year")
        .agg(
            solar=("solar_gen_total_mu", "sum"),
            wind=("wind_gen_total_mu", "sum"),
            days=("date", "nunique"),
        )
        .reset_index()
    )
    yearly = yearly[yearly["year"] >= 2019]

    latest_date = daily["date"].max()
    last365 = daily[daily["date"] > latest_date - pd.Timedelta(days=365)]
    regional = [
        {
            "region": r.upper(),
            "solar": _fnum(last365[f"solar_gen_{r}_mu"].sum(), 0),
            "wind": _fnum(last365[f"wind_gen_{r}_mu"].sum(), 0),
        }
        for r in REGIONS
    ]

    # Duck curve: average 15-min profile of each calendar month, from SCADA
    # (Era 3, 2024-11 on). era3_df already had drop_bad_days() applied, so
    # known-broken SCADA days don't distort the averages.
    sc = era3_df[["date", "time", "demand_met_mw", "solar_mw", "wind_mw"]].copy()
    sc["month"] = pd.to_datetime(sc["date"]).dt.strftime("%Y-%m")
    prof = sc.groupby(["month", "time"])[["demand_met_mw", "solar_mw", "wind_mw"]].mean()
    slots = sorted(sc["time"].unique())
    duck = {}
    for month, g in prof.groupby(level=0):
        g = g.droplevel(0).reindex(slots)
        duck[month] = {
            "demand": [None if pd.isna(v) else int(round(v)) for v in g["demand_met_mw"]],
            "solar": [None if pd.isna(v) else int(round(v)) for v in g["solar_mw"]],
            "wind": [None if pd.isna(v) else int(round(v)) for v in g["wind_mw"]],
        }

    best_res = daily.loc[daily["share_res_pct"].idxmax()]
    best_solar = daily.loc[daily["solar_gen_total_mu"].idxmax()]
    peak_slot = sc.loc[sc["solar_mw"].idxmax()]
    records = {
        "maxResShare": {"date": best_res["date"].strftime("%Y-%m-%d"), "value": _fnum(best_res["share_res_pct"])},
        "maxSolarDay": {
            "date": best_solar["date"].strftime("%Y-%m-%d"),
            "value": _fnum(best_solar["solar_gen_total_mu"], 1),
        },
        "maxSolarSlot": {
            "date": str(peak_slot["date"])[:10],
            "time": str(peak_slot["time"]),
            "value": _fnum(peak_slot["solar_mw"], 0),
        },
    }

    return {
        "asOf": latest_date.strftime("%Y-%m-%d"),
        "monthly": columnar(
            monthly, {"solar": 1, "wind": 1, "hydro": 1, "res": 1, "total": 0, "resShare": 2, "nonFossilShare": 2}
        ),
        "yearly": [
            {"year": int(r.year), "solar": _fnum(r.solar, 0), "wind": _fnum(r.wind, 0), "days": int(r.days)}
            for r in yearly.itertuples()
        ],
        "regional": regional,
        "duck": {"slots": [str(s) for s in slots], "months": sorted(duck), "profiles": duck},
        "records": records,
    }
