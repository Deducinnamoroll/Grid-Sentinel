"""
weather.py -- Weather features for the Study 1 demand forecast (added 2026-12-23).

The per-state weather in Dataset/weather_daily.csv and weather_forecast_d1.csv
(Scrapings/fetch_weather.py) is turned into national figures, each state
weighted by its share of energy met over 2019-2022. Those years are the
backtest's training period, so the weights carry no information from the test
years; shares move slowly, so they do not need updating often.

The model predicts the change in peak from the made day to the target day, so
it gets the target day's weather, the made day's weather, and the change
between them.
"""

from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
STATES_CSV = REPO / "Dataset" / "study3_states.csv"

BASE_VARS = ["tmax_c", "tmean_c", "app_tmax_c", "rh_mean_pct", "precip_mm", "sw_rad_mj"]
# Cooling and heating degrees: how far the day's mean sits above 24 C or below 18 C.
DERIVED = {"cdd": lambda t: (t - 24).clip(lower=0), "hdd": lambda t: (18 - t).clip(lower=0)}
NATIONAL_VARS = BASE_VARS + list(DERIVED) + ["nr_tmean_c"]

WEATHER_FEATURES = (
    [f"wx_{v}_t" for v in NATIONAL_VARS]
    + [f"wx_{v}_chg" for v in ["tmax_c", "tmean_c", "app_tmax_c", "cdd", "hdd", "nr_tmean_c", "precip_mm"]]
)


def state_weights() -> pd.Series:
    s = pd.read_csv(STATES_CSV, usecols=["date", "state", "energy_met_mu"], parse_dates=["date"])
    s = s[(s["date"] >= "2019-01-01") & (s["date"] <= "2022-12-31")]
    w = s.groupby("state")["energy_met_mu"].sum()
    return w


def national_weather(wx: pd.DataFrame) -> pd.DataFrame:
    """Per-state daily weather (columns date, state, region, BASE_VARS) -> one row
    per date of energy-weighted national values. A date is left out if any state
    is missing, so a gap never shifts the weights."""
    w = state_weights()
    wx = wx[wx["state"].isin(w.index)].copy()
    for name, f in DERIVED.items():
        wx[name] = f(wx["tmean_c"])
    wx["w"] = wx["state"].map(w)
    n_states = wx["state"].nunique()
    complete = wx.dropna(subset=BASE_VARS).groupby("date")["state"].transform("nunique") == n_states
    wx = wx[wx.index.isin(wx.dropna(subset=BASE_VARS).index[complete.values])]

    def wmean(g, cols):
        return (g[cols].multiply(g["w"], axis=0)).sum() / g["w"].sum()

    out = wx.groupby("date").apply(lambda g: wmean(g, BASE_VARS + list(DERIVED)), include_groups=False)
    nr = wx[wx["region"] == "NR"].groupby("date").apply(lambda g: wmean(g, ["tmean_c"]), include_groups=False)
    out["nr_tmean_c"] = nr["tmean_c"]
    return out.reset_index()


def weather_features(feat: pd.DataFrame, made_wx: pd.DataFrame, target_wx: pd.DataFrame) -> pd.DataFrame:
    """Adds WEATHER_FEATURES to a feature table with `date` (made day) and
    `target_date`. made_wx: weather of the made day (observed); target_wx:
    weather of the target day (observed in training, forecast when live)."""
    out = feat.copy()
    t = target_wx.set_index("date")[NATIONAL_VARS]
    d0 = made_wx.set_index("date")[NATIONAL_VARS]
    for v in NATIONAL_VARS:
        out[f"wx_{v}_t"] = out["target_date"].map(t[v]).values
    for v in ["tmax_c", "tmean_c", "app_tmax_c", "cdd", "hdd", "nr_tmean_c", "precip_mm"]:
        out[f"wx_{v}_chg"] = out[f"wx_{v}_t"] - out["date"].map(d0[v]).values
    return out
