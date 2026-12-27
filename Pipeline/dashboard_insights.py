"""Records, a plain-English summary of the latest day, and the stress calendar,
for the dashboard (added 2026-12-22). Pure functions of study1_daily (and,
for the summary's peak time, the Era 3 SCADA frame); build_dashboard_data.py
calls them and writes the results into overview.json and reliability.json.

Kept apart from build_dashboard_data.py so tests can call them on a small
made-up frame without loading the datasets. See
Pipeline/docs/dashboard_insights_notes.md.
"""

import numpy as np
import pandas as pd

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

# The records board. "worse" marks a record nobody wants (the most demand
# left unserved, the most time with frequency outside its band); the UI words
# those differently but they are computed the same way, as daily maxima.
RECORDS = [
    {"id": "peak", "col": "max_demand_met_total_mw", "label": "Peak demand met", "unit": "MW", "digits": 0},
    {"id": "energy", "col": "energy_met_total_mu", "label": "Energy met in a day", "unit": "MU", "digits": 1},
    {"id": "solar", "col": "solar_gen_total_mu", "label": "Solar generation in a day", "unit": "MU", "digits": 1},
    {"id": "wind", "col": "wind_gen_total_mu", "label": "Wind generation in a day", "unit": "MU", "digits": 1},
    {"id": "res", "col": "share_res_pct", "label": "Renewable share of generation", "unit": "%", "digits": 1},
    {
        "id": "shortage",
        "col": "energy_shortage_total_mu",
        "label": "Demand left unserved in a day",
        "unit": "MU",
        "digits": 1,
        "worse": True,
    },
    {
        "id": "outband",
        "col": "outband_pct",
        "label": "Time with frequency outside its band",
        "unit": "%",
        "digits": 1,
        "worse": True,
    },
]


def _r(v, digits):
    if v is None or pd.isna(v):
        return None
    return int(round(float(v))) if digits == 0 else round(float(v), digits)


def _with_outband(daily):
    d = daily.sort_values("date").reset_index(drop=True).copy()
    d["outband_pct"] = d["freq_pct_below_499"] + d["freq_pct_above_5005"]
    return d


def build_records(daily):
    """For each metric: the all-time daily record, the latest day's value and
    its rank among every reported day, and the record's progression (each day
    it was broken), which the UI draws as a step line."""
    # From 2019, like the rest of the dashboard (the dataset opens on 2018-12-31).
    d = _with_outband(daily)
    d = d[d["date"] >= "2019-01-01"]
    latest_date = d["date"].iloc[-1]
    out = []
    for spec in RECORDS:
        s = d.set_index("date")[spec["col"]].dropna()
        if s.empty:
            continue
        rec_date = s.idxmax()
        latest = s.get(latest_date)
        # Rank 1 = the record. Ties share the better rank.
        rank = int((s > latest).sum()) + 1 if latest is not None and not pd.isna(latest) else None
        running = s.cummax()
        broken = running[running.diff().fillna(1) > 0]
        out.append(
            {
                "id": spec["id"],
                "label": spec["label"],
                "unit": spec["unit"],
                "worse": bool(spec.get("worse")),
                "value": _r(s.max(), spec["digits"]),
                "date": rec_date.strftime("%Y-%m-%d"),
                "latest": _r(latest, spec["digits"]),
                "rank": rank,
                "days": int(s.size),
                "steps": {
                    "date": [x.strftime("%Y-%m-%d") for x in broken.index],
                    "value": [_r(v, spec["digits"]) for v in broken.values],
                },
            }
        )
    return out


def _fmt_mw(v, digits=0):
    """Indian digit grouping, as the rest of the dashboard shows numbers."""
    if digits:
        whole, frac = f"{float(v):.{digits}f}".split(".")
        return f"{_fmt_mw(int(whole))}.{frac}"
    s = str(int(round(v)))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def _fmt_date(ts):
    return f"{ts.day} {MONTHS[ts.month - 1]} {ts.year}"


def _peak_time(era3_df, date):
    if era3_df is None:
        return None
    day = era3_df[pd.to_datetime(era3_df["date"]) == date]
    day = day.dropna(subset=["demand_met_mw"])
    if day.empty:
        return None
    return str(day.loc[day["demand_met_mw"].idxmax(), "time"])[:5]


def _day_curve(era3_df, date):
    """The day's 96 fifteen-minute demand readings (MW), drawn beside the
    summary. None when SCADA has no rows for the day."""
    if era3_df is None:
        return None
    day = era3_df[pd.to_datetime(era3_df["date"]) == date].drop_duplicates("time")
    if day["demand_met_mw"].dropna().empty:
        return None
    slots = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
    day = day.assign(slot=day["time"].astype(str).str[:5]).set_index("slot").reindex(slots)
    return [None if pd.isna(v) else int(round(v)) for v in day["demand_met_mw"]]


def build_day_summary(daily, era3_df=None, records=None):
    """A few plain sentences about the latest day, built only from that day's
    reported figures and comparisons with earlier days. Returns the date and
    a list of sentences (the UI joins them into one paragraph)."""
    d = _with_outband(daily)
    row = d.iloc[-1]
    date = row["date"]
    earlier = d.iloc[:-1]
    out = []

    peak = row["max_demand_met_total_mw"]
    if not pd.isna(peak):
        t = _peak_time(era3_df, date)
        # The time comes from the 15-minute SCADA readings, whose highest slot
        # is a little below the report's peak (taken at finer resolution), so
        # it is worded as approximate.
        s = f"On {_fmt_date(date)}, India's grid met a peak demand of {_fmt_mw(peak)} MW" + (
            f", around {t}" if t else ""
        )
        prev = earlier["max_demand_met_total_mw"].dropna()
        # Only earlier years' days of this month: without at least one, every
        # day of the first year would be a "month record".
        past_years = earlier[(earlier["date"].dt.month == date.month) & (earlier["date"].dt.year < date.year)]
        same_month = earlier[earlier["date"].dt.month == date.month]["max_demand_met_total_mw"].dropna()
        if past_years["max_demand_met_total_mw"].dropna().empty:
            same_month = same_month.iloc[:0]
        higher = earlier[earlier["max_demand_met_total_mw"] >= peak]
        if not prev.empty and peak > prev.max():
            s += ", a new all-time record."
        elif not same_month.empty and peak > same_month.max():
            s += f", the highest of any {MONTHS[date.month - 1]} day on record."
        elif not higher.empty and (date - higher["date"].iloc[-1]).days >= 60:
            s += f", the highest since {_fmt_date(higher['date'].iloc[-1])}."
        else:
            s += "."
        out.append(s)

    total = row["gen_total_mu"]
    if not pd.isna(total) and total > 0:
        pct = lambda c: row[c] / total * 100  # noqa: E731
        out.append(
            f"Coal supplied {pct('gen_coal_mu'):.0f}% of generation, wind, solar and other renewables "
            f"{pct('gen_res_mu'):.0f}%, and large hydro {pct('gen_hydro_mu'):.0f}%."
        )

    # Other records set on this very day.
    for rec in records or []:
        if rec["id"] in ("solar", "wind", "res", "energy") and rec["date"] == date.strftime("%Y-%m-%d"):
            unit = "%" if rec["unit"] == "%" else f" {rec['unit']}"
            digits = next(x["digits"] for x in RECORDS if x["id"] == rec["id"])
            out.append(f"{rec['label']} set a new record: {_fmt_mw(rec['value'], digits)}{unit}.")

    outband = row["outband_pct"]
    if not pd.isna(outband):
        in_band = 100 - outband
        year = d[(d["date"] > date - pd.Timedelta(days=365)) & (d["date"] <= date)]["outband_pct"].dropna()
        s = f"Frequency stayed between 49.9 and 50.05 Hz for {in_band:.0f}% of the day"
        s += f", against {100 - year.mean():.0f}% on an average day of the past year." if len(year) > 30 else "."
        out.append(s)

    short = row["energy_shortage_total_mu"]
    if not pd.isna(short):
        if short < 0.05:
            out.append("No measurable demand went unserved.")
        else:
            peak_short = row["peak_shortage_total_mw"]
            s = f"{short:.1f} MU of demand went unserved"
            s += (
                f", with a peak shortfall of {_fmt_mw(peak_short)} MW."
                if not pd.isna(peak_short) and peak_short > 0
                else "."
            )
            out.append(s)

    return {"date": date.strftime("%Y-%m-%d"), "sentences": out, "curve": _day_curve(era3_df, date)}


def build_stress_calendar(daily):
    """One value per day for three measures of strain:
    demandPct  peak demand as a % of that calendar year's highest peak, so it
               reads the same in 2019 and 2026 although demand grew a lot in
               between. (A trailing 365-day maximum was tried first, but the
               dataset opens on 2018-12-31, so through 2019 the window was
               short and nearly every day looked close to its peak.) The
               current year is measured against its highest peak so far;
    outband    % of the day frequency spent outside 49.9 to 50.05 Hz;
    shortage   energy left unserved (MU)."""
    d = _with_outband(daily).set_index("date")
    peak = d["max_demand_met_total_mw"].where(d["max_demand_met_total_mw"] > 0)
    year_max = peak.groupby(peak.index.year).transform("max")
    out = pd.DataFrame(
        {
            "date": d.index.strftime("%Y-%m-%d"),
            "demandPct": (peak / year_max * 100).round(1).values,
            "outband": d["outband_pct"].round(1).values,
            "shortage": d["energy_shortage_total_mu"].round(2).values,
        }
    )
    # 2018-12-31 is the dataset's first row; the calendar starts at 2019.
    out = out[out["date"] >= "2019-01-01"]
    return {c: [None if (isinstance(v, float) and np.isnan(v)) else v for v in out[c].tolist()] for c in out.columns}
