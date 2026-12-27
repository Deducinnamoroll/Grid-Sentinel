"""
horizon_bias.py -- does the forecast's weekday bias come from the horizon?

The live forecast predicts the peak two days after the latest report, as a
change from that day (ML/Study1/predict.py), and ran +1.5% on Sundays and
-1.4% on Tuesdays in 2024 to 2026 (paper_eval.py part 8). Hypothesis: the
bias comes from which weekday the forecast starts from (a Sunday forecast
starts from a Friday), not from the target weekday itself. If so, its pattern
should move with the horizon and nearly vanish at 7 days, where every
forecast starts from the same weekday it predicts.

For each horizon h = 1..7 days: the live model's recipe (LightGBM on the change
from the made day, lags and calendar, the target day's observed weather, the
holiday correction with festival windows), trained 2019 to 2022, validation
2023, test 2024 on. Observed weather is used at every horizon so that weather
forecast skill, which falls with lead time, does not mix into the comparison.
Reported: MAPE, the mean signed error by target weekday, their spread, and
what the live weekday correction (half the mean error of the last 26
same-weekday forecasts) does at each horizon.

Run by hand: python ML/Study1/horizon_bias.py  (about 2 minutes)
Results: Pipeline/docs/study1_horizon_bias_notes.md
"""

import sys
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtest import CALENDAR, REPO, weekday_bias  # noqa: E402
from features import (
    NATIONAL_WINDOWS,
    TARGET,
    HolidayCorrection,  # noqa: E402
    build_feature_table,
    make_ahead_target,
)
from paper_common import dm_test  # noqa: E402
from weather import MODEL_FEATURES, MODEL_VARS, national_weather, weather_features  # noqa: E402

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
LGB = dict(learning_rate=0.03, random_state=42, verbosity=-1, deterministic=True, force_row_wise=True)


def run(h, daily, wx, corr):
    feat = make_ahead_target(build_feature_table(daily), horizon=h)
    feat["target_date"] = feat["date"] + pd.Timedelta(days=h)
    base = [c for c in feat.columns if c.startswith((f"{TARGET}_lag", f"{TARGET}_roll")) or c in CALENDAR]
    feat = feat.dropna(subset=[f"{TARGET}_lag365", TARGET]).reset_index(drop=True)
    feat = weather_features(feat, made_wx=wx, target_wx=wx, vars_=MODEL_VARS)
    cols = base + MODEL_FEATURES
    fac = np.array([corr.factor(d, t) for d, t in zip(feat["date"], feat["target_date"])])
    today = feat[f"{TARGET}_today"].values
    y = feat[TARGET].values - today
    tr = (feat["date"] <= "2022-12-31").values
    va = ((feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")).values
    te = (feat["target_date"] >= "2024-01-20").values & feat[MODEL_FEATURES].notna().all(axis=1).values
    m = lgb.LGBMRegressor(n_estimators=1000, **LGB)
    m.fit(
        feat.loc[tr, cols],
        y[tr],
        eval_set=[(feat.loc[va, cols], y[va])],
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    pred = (m.predict(feat.loc[te, cols]) + today[te]) * fac[te]
    act = feat.loc[te, TARGET].values
    made, tgt = feat.loc[te, "date"].values, feat.loc[te, "target_date"].values
    corrected = weekday_bias(made, tgt, pred, act, k=26, shrink=0.5, min_n=4)
    return pd.DataFrame(
        {"target": pd.to_datetime(tgt), "made": pd.to_datetime(made), "act": act, "pred": pred, "corr": corrected}
    )


def main():
    daily = (
        pd.read_csv(REPO / "Dataset/study1_daily.csv", parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    )
    wx = national_weather(pd.read_csv(REPO / "Dataset/weather_daily.csv", parse_dates=["date"]))
    corr = HolidayCorrection(daily.set_index("date")[TARGET], windows=NATIONAL_WINDOWS)
    runs = {h: run(h, daily, wx, corr) for h in range(1, 8)}
    common = set.intersection(*(set(r["target"]) for r in runs.values()))
    print(
        f"Same {len(common)} target days at every horizon (2024-01-20 on); signed error = (forecast - actual) / actual"
    )
    print(f"\n{'h':>2} {'MAPE':>6}  " + "".join(f"{d:>7}" for d in DAYS) + "   spread   +correction   DM (p)")
    for h, r in runs.items():
        r = r[r["target"].isin(common)].reset_index(drop=True)
        e = (r.pred - r.act) / r.act * 100
        ape, ape_c = e.abs(), ((r["corr"] - r.act) / r.act * 100).abs()
        by = e.groupby(r.target.dt.dayofweek).mean()
        _, dm, p = dm_test(ape_c.values, ape.values, h=h)
        print(
            f"{h:>2} {ape.mean():>5.2f}%  "
            + "".join(f"{by[i]:>+6.2f}%" for i in range(7))
            + f"   {by.std():>5.2f}   {ape_c.mean():>5.2f}%       {dm:+5.2f} ({p:.2g})"
        )
    print("\nBy the weekday each forecast STARTS from (made day), signed error:")
    print(f"{'h':>2}      " + "".join(f"{d:>7}" for d in DAYS) + "   spread")
    for h, r in runs.items():
        r = r[r["target"].isin(common)]
        e = (r.pred - r.act) / r.act * 100
        by = e.groupby(r.made.dt.dayofweek).mean()
        print(f"{h:>2}      " + "".join(f"{by[i]:>+6.2f}%" for i in range(7)) + f"   {by.std():>5.2f}")


if __name__ == "__main__":
    main()
