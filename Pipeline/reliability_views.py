"""The reliability and regions tabs."""

import pandas as pd
from dashboard_common import DATASET_DIR, REGIONS, _fnum, columnar
from supply_views import _monthly_mean

# --- Reliability ------------------------------------------------------------


def build_reliability(daily):
    keep = {
        "freq_fvi": "fvi",
        "freq_pct_below_499": "below",
        "freq_pct_499_5005": "inBand",
        "freq_pct_above_5005": "above",
        "outage_total_total_mw": "outage",
        "energy_shortage_total_mu": "shortageMu",
        "peak_shortage_total_mw": "peakShortageMw",
    }
    d = daily[["date"] + list(keep)].rename(columns=keep)
    d_out = d.copy()
    d_out["date"] = d_out["date"].dt.strftime("%Y-%m-%d")

    outage_cols = [f"outage_total_{r}_mw" for r in REGIONS] + ["outage_central_total_mw", "outage_state_total_mw"]
    short_cols = [f"energy_shortage_{r}_mu" for r in REGIONS]
    om = _monthly_mean(daily, outage_cols)
    om.columns = ["month"] + [r.upper() for r in REGIONS] + ["central", "state"]
    sm = _monthly_mean(daily, short_cols)
    sm.columns = ["month"] + [r.upper() for r in REGIONS]

    yr = d.assign(year=d["date"].dt.year)
    yr = (
        yr[yr["year"] >= 2019]
        .groupby("year")
        .agg(
            inBand=("inBand", "mean"),
            fvi=("fvi", "mean"),
            outage=("outage", "mean"),
            shortageMu=("shortageMu", "sum"),
            days=("date", "nunique"),
        )
        .reset_index()
    )

    # Study 3 (added 2026-12-23): monthly energy not served against days of
    # coal stock at power stations (CEA monthly coal statement, from 2023-04).
    coal = None
    coal_csv = DATASET_DIR / "cea_coal_monthly.csv"
    if coal_csv.exists():
        cm = pd.read_csv(coal_csv)[["month", "days_of_stock"]]
        sh = d.assign(month=d["date"].dt.strftime("%Y-%m")).groupby("month")["shortageMu"].mean().rename("shortage")
        cm = cm.merge(sh.reset_index(), on="month", how="left").rename(columns={"days_of_stock": "coalDays"})
        coal = columnar(cm, {"coalDays": 1, "shortage": 2})

    return {
        "asOf": d_out["date"].iloc[-1],
        "coalShortage": coal,
        "daily": columnar(
            d_out, {"fvi": 3, "below": 2, "inBand": 2, "above": 2, "outage": 0, "shortageMu": 2, "peakShortageMw": 0}
        ),
        "outageMonthly": columnar(om, {c: 0 for c in om.columns if c != "month"}),
        "shortageMonthly": columnar(sm, {c: 3 for c in sm.columns if c != "month"}),
        "yearly": [
            {
                "year": int(r.year),
                "inBand": _fnum(r.inBand),
                "fvi": _fnum(r.fvi, 3),
                "outage": _fnum(r.outage, 0),
                "shortageMu": _fnum(r.shortageMu, 1),
                "days": int(r.days),
            }
            for r in yr.itertuples()
        ],
    }


# --- Regions (States tab, added 2026-11-10) -----------------------------------


def build_regions(daily):
    """Regional demand: monthly peak and average daily energy per region since
    2019, each region's share and growth over the last 365 days, and the
    latest day's section A figures (max demand, evening peak, shortage at the
    evening peak). The evening-peak columns were repaired on 2026-11-10 (see
    Pipeline/docs/parse_psp_pdf_xls_notes.md)."""
    peak_cols = [f"max_demand_met_{r}_mw" for r in REGIONS]
    energy_cols = [f"energy_met_{r}_mu" for r in REGIONS]
    d = daily.set_index("date")
    pm = d[peak_cols].resample("MS").max()
    em = d[energy_cols].resample("MS").mean()
    monthly = pd.DataFrame({"month": pm.index.strftime("%Y-%m")})
    for r in REGIONS:
        monthly[f"peak_{r}"] = pm[f"max_demand_met_{r}_mw"].values
        monthly[f"energy_{r}"] = em[f"energy_met_{r}_mu"].values

    latest_date = daily["date"].max()
    w1 = daily[daily["date"] > latest_date - pd.Timedelta(days=365)]
    w0 = daily[
        (daily["date"] <= latest_date - pd.Timedelta(days=365)) & (daily["date"] > latest_date - pd.Timedelta(days=730))
    ]
    total1 = w1[energy_cols].sum().sum()
    last = daily.iloc[-1]
    summary = []
    for r in REGIONS:
        e1, e0 = w1[f"energy_met_{r}_mu"].sum(), w0[f"energy_met_{r}_mu"].sum()
        summary.append(
            {
                "region": r.upper(),
                "energyMu": _fnum(e1, 0),
                "sharePct": _fnum(e1 / total1 * 100, 1) if total1 else None,
                "growthPct": _fnum((e1 / e0 - 1) * 100, 2) if e0 and len(w0) >= 360 else None,
                "peakMw": _fnum(w1[f"max_demand_met_{r}_mw"].max(), 0),
                "latestMaxMw": _fnum(last[f"max_demand_met_{r}_mw"], 0),
                "latestEveningMw": _fnum(last[f"evening_peak_demand_{r}_mw"], 0),
                "latestShortageMw": _fnum(last[f"peak_shortage_{r}_mw"], 0),
                "latestEnergyMu": _fnum(last[f"energy_met_{r}_mu"], 1),
            }
        )
    return {
        "asOf": latest_date.strftime("%Y-%m-%d"),
        "monthly": columnar(monthly, {c: (0 if c.startswith("peak") else 1) for c in monthly.columns if c != "month"}),
        "summary": summary,
    }
