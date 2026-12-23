"""
weather.py -- Weather features for the Study 1 demand forecast (added 2026-12-23).

The per-state weather in Dataset/weather_daily.csv and weather_forecast_d1.csv
(Scrapings/fetch_weather.py) is turned into national figures, each state
weighted by its share of energy met over 2019-2022. Those years are the
backtest's training period, so the weights carry no information from the test
years; shares move slowly, so they do not need updating often.

The model predicts the change in peak from the made day to the target day, so
it gets the target day's weather and its change from the made day.

Regional and state forecasts (added 2026-12-23) use area_weather() over that
region's states, or the one state, with AREA_FEATURES (no Northern Region
temperature, which only the national model needs).

The national demand model also gets each region's maximum temperature (and
its change) and rain, MODEL_VARS (added 2026-12-23): national averages hide
local heat and storms. In ML/Study1/paper_eval.py part 7, with the festival
windows, it took the backtest from 1.94% to 1.88% (rolling origin 1.87% to
1.84%, better in every year). WEATHER_FEATURES (national only) is unchanged
for Study 2 and Study 3.
"""

from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
STATES_CSV = REPO / "Dataset" / "study3_states.csv"

BASE_VARS = ["tmax_c", "tmean_c", "app_tmax_c", "rh_mean_pct", "precip_mm", "sw_rad_mj"]
# Cooling and heating degrees: how far the day's mean sits above 24 C or below 18 C.
DERIVED = {"cdd": lambda t: (t - 24).clip(lower=0), "hdd": lambda t: (18 - t).clip(lower=0)}
AREA_VARS = BASE_VARS + list(DERIVED)
NATIONAL_VARS = AREA_VARS + ["nr_tmean_c"]
REGIONS = ["NR", "WR", "SR", "ER", "NER"]
REGIONAL_VARS = [f"{r.lower()}_tmax_c" for r in REGIONS] + [f"{r.lower()}_precip_mm" for r in REGIONS]
MODEL_VARS = NATIONAL_VARS + REGIONAL_VARS  # the national demand model (predict.py)
CHANGE_VARS = (["tmax_c", "tmean_c", "app_tmax_c", "cdd", "hdd", "nr_tmean_c", "precip_mm"]
               + [f"{r.lower()}_tmax_c" for r in REGIONS])


def feature_names(vars_=NATIONAL_VARS) -> list:
    return [f"wx_{v}_t" for v in vars_] + [f"wx_{v}_chg" for v in CHANGE_VARS if v in vars_]


WEATHER_FEATURES = feature_names(NATIONAL_VARS)
AREA_FEATURES = feature_names(AREA_VARS)
MODEL_FEATURES = feature_names(MODEL_VARS)


def state_weights() -> pd.Series:
    s = pd.read_csv(STATES_CSV, usecols=["date", "state", "energy_met_mu"], parse_dates=["date"])
    s = s[(s["date"] >= "2019-01-01") & (s["date"] <= "2022-12-31")]
    w = s.groupby("state")["energy_met_mu"].sum()
    return w


def area_weather(wx: pd.DataFrame, states=None) -> pd.DataFrame:
    """Per-state daily weather (columns date, state, BASE_VARS) -> energy-weighted
    values for the given states (all of them if None), indexed by date. A date
    is left out if any of those states is missing, so a gap never shifts the
    weights. One state gives that state's own weather."""
    w = state_weights()
    if states is not None:
        w = w[w.index.isin(list(states))]
    wx = wx[wx["state"].isin(w.index)].dropna(subset=BASE_VARS).copy()
    if wx.empty:
        return pd.DataFrame(columns=AREA_VARS)
    for name, f in DERIVED.items():
        wx[name] = f(wx["tmean_c"])
    wx = wx[wx.groupby("date")["state"].transform("nunique") == wx["state"].nunique()]
    wx["w"] = wx["state"].map(w)
    num = wx[AREA_VARS].multiply(wx["w"], axis=0).groupby(wx["date"]).sum()
    return num.div(wx.groupby("date")["w"].sum(), axis=0)


def national_weather(wx: pd.DataFrame) -> pd.DataFrame:
    """One row per date of national values (AREA_VARS) plus the Northern
    Region's mean temperature, which has the widest seasonal swing, and each
    region's maximum temperature and rain (REGIONAL_VARS)."""
    out = area_weather(wx)
    for reg in REGIONS:
        part = area_weather(wx, wx.loc[wx["region"] == reg, "state"].unique())
        if reg == "NR":
            out["nr_tmean_c"] = part["tmean_c"]
        out[f"{reg.lower()}_tmax_c"] = part["tmax_c"]
        out[f"{reg.lower()}_precip_mm"] = part["precip_mm"]
    return out.dropna().rename_axis("date").reset_index()


def weather_features(feat: pd.DataFrame, made_wx: pd.DataFrame, target_wx: pd.DataFrame,
                     vars_=NATIONAL_VARS) -> pd.DataFrame:
    """Adds WEATHER_FEATURES to a feature table with `date` (made day) and
    `target_date`. made_wx: weather of the made day (observed); target_wx:
    weather of the target day (observed in training, forecast when live)."""
    out = feat.copy()
    t = target_wx.set_index("date")[vars_] if "date" in target_wx else target_wx[vars_]
    d0 = made_wx.set_index("date")[vars_] if "date" in made_wx else made_wx[vars_]
    for v in vars_:
        out[f"wx_{v}_t"] = out["target_date"].map(t[v]).values
    for v in [c for c in CHANGE_VARS if c in vars_]:
        out[f"wx_{v}_chg"] = out[f"wx_{v}_t"] - out["date"].map(d0[v]).values
    return out
