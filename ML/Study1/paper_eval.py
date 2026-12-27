"""
paper_eval.py -- The evaluation a paper on the national forecast needs
(added 2026-12-23). Four parts, all on the same 2-day-ahead target as the live
forecast (predict.py), and only with information a live run would have had:
the day-ahead weather forecast, never the weather that happened.

1. Baselines and ablation (fixed split, as backtest.py: train 2019-2022,
   validation 2023, test 2024 on). Naive persistence, seasonal naive (the
   same weekday a week earlier), a seasonal ARIMA, a ridge regression with
   the same features, and LightGBM with and without the holiday correction
   and the weather. Every arm is compared with the full model (LightGBM,
   weather, holiday correction: the live model) by a Diebold-Mariano test on
   absolute percentage error, with the Harvey, Leybourne and Newbold
   small-sample correction.

2. Against Grid-India. The same test of our full model against NLDC's own
   published day-ahead peak error (measure = peak, to 2026-01-13).

3. Rolling origin. Instead of one model trained on 2019-2022, the full model
   is retrained every 28 days on everything known by then (the last year held
   out for early stopping, then refitted on all of it) and forecasts the next
   28 days, from 2024 (the first year with a complete stored day-ahead
   weather forecast; before 2024 it has temperature only). Reported beside
   the fixed split on the same days.

4. Ranges (80%) on the rolling-origin forecasts. 2024 is a burn-in year that
   builds up past errors; ranges are scored from 2025, when the seasonal
   method has a previous year of the same season. Each method sees
   only errors whose actual was known on the made day:
     fixed         +/- the 80th percentile of the validation-year error (2023)
     rolling       +/- the 80th percentile of the last 180 known errors (live)
     seasonal      the same, from known errors whose target fell within 45
                   calendar days of this target's day of the year, in any
                   past year (falls back to rolling with fewer than 60)
     ACI           rolling, with the level adjusted after every scored day
                   (adaptive conformal inference, Gibbs and Candes 2021):
                   alpha <- alpha + gamma * (0.2 - miss), gamma = 0.01
     seasonal+ACI  both
   Scored by coverage overall and in each season, the spread of monthly
   coverage (lower: more even through the year), average width, and the
   interval score (Gneiting and Raftery 2007; lower is better), which charges
   width and, for misses, 2 / 0.2 times the distance outside.

5. Regions and states (added 2026-12-23). For each of the 5 regions and each
   state with weather (backtest.area_eval: the same fixed split, each area's
   own states' weather), a Diebold-Mariano test of weather against no weather
   and of the weather model against naive persistence. With 27 tests, the
   p-values are adjusted for multiple testing (Holm, which controls the
   chance of any false claim; and Benjamini-Hochberg, the false discovery
   rate), and the count significant at 5% after adjustment is reported.
   5b: the same areas with the national festival windows, and with a blend
   of the model and holiday-corrected persistence (weight chosen on 2023).

6. Worst days (added 2026-12-23). The 20 largest errors of the live model in
   part 1, each with what the data says about it: the holiday named for the
   target day (and its correction), the weekday, how unusual the made day
   itself was (its peak against the 7 days before; a low made day drags the
   forecast down), how far the day-ahead weather forecast missed the national
   maximum temperature, the rain that fell, and unserved energy that day. Then
   how the error is spread: the share of all squared error from the worst 5%
   of days, and the mean error by kind of day.

7. Candidate improvements (added 2026-12-23), suggested by part 6, each
   against the live model on the same days and split:
     regional weather  each region's maximum temperature, its change from the
                       made day, and rain (15 features), since national
                       averages hide local heat and storms
     spread            how unevenly the weather moves: the energy-weighted
                       spread of the states' temperature change, the share of
                       energy in states cooling by 3 C or more, and in states
                       forecast 10 mm of rain or more
     festival windows  days around Holi, Dussehra and the two Eids keyed like
                       Diwali's window (HolidayCorrection.WINDOWS)
   Scored overall, in April to June, and on days within two days of a
   festival, with a Diebold-Mariano test against live.

8. Weekday bias (added 2026-12-23). The live model over-forecasts Sundays
   (+1.5% on average, every year) and under-forecasts Tuesdays (-1.4%): a
   Sunday forecast starts from a Friday, a Tuesday one from a Sunday. Each
   forecast is divided by 1 + the mean signed error of the last K forecasts
   for the same target weekday whose actual was known on the made day (at
   least 4), optionally shrunk by half; scored on the fixed-split and the
   rolling-origin forecasts, with a Diebold-Mariano test against no
   correction.

Reproducibility: the run prints the data snapshot it used (last date and a
short SHA-256 of study1_daily.csv and the two weather files) and the library
versions. LightGBM is seeded (random_state 42) and run with deterministic
settings, so the same data and versions give the same numbers; two runs on
2026-12-23 printed identical output.

Usage:
    python ML/Study1/paper_eval.py               # every part, about 5 minutes
    python ML/Study1/paper_eval.py --parts 1,2,6 # some parts (3 is needed by 4)
"""

import hashlib
import platform
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from paper_accuracy import part1, part2, part3
from paper_areas import part4, part5
from paper_common import LGB, ape, dm_test, holm_bh
from paper_robustness import part6, part7, part8

__all__ = [
    "LGB",
    "ape",
    "dm_test",
    "holm_bh",
    "main",
    "part4",
]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtest import REPO, load  # noqa: E402
from features import TARGET  # noqa: E402
from weather import MODEL_FEATURES, MODEL_VARS, weather_features  # noqa: E402

warnings.filterwarnings("ignore")


def _snapshot():
    def sha(name):
        return hashlib.sha256((REPO / "Dataset" / name).read_bytes()).hexdigest()[:12]

    import lightgbm
    import scipy
    import sklearn
    import statsmodels

    last = pd.read_csv(REPO / "Dataset/study1_daily.csv", usecols=["date"])["date"].max()
    print(
        f"Data: study1_daily.csv to {last} (sha256 {sha('study1_daily.csv')}), weather_daily {sha('weather_daily.csv')}, "
        f"weather_forecast_d1 {sha('weather_forecast_d1.csv')}"
    )
    print(
        f"Python {platform.python_version()}, lightgbm {lightgbm.__version__}, statsmodels {statsmodels.__version__}, "
        f"scikit-learn {sklearn.__version__}, scipy {scipy.__version__}, pandas {pd.__version__}, numpy {np.__version__}"
    )


def main():
    parts = {1, 2, 3, 4, 5, 6, 7, 8}
    if "--parts" in sys.argv:
        parts = {int(x) for x in sys.argv[sys.argv.index("--parts") + 1].split(",")}
    if 4 in parts:
        parts.add(3)
    if parts & {2, 6, 7, 8}:
        parts.add(1)
    _snapshot()
    daily, feat, base_cols, actual_wx, fc_wx, factors = load()
    with_actual = weather_features(feat, made_wx=actual_wx, target_wx=actual_wx, vars_=MODEL_VARS)
    with_fc = weather_features(feat, made_wx=actual_wx, target_wx=fc_wx, vars_=MODEL_VARS)
    te = (feat["date"] >= "2024-01-01").values
    usable = (
        te & with_actual[MODEL_FEATURES].notna().all(axis=1).values & with_fc[MODEL_FEATURES].notna().all(axis=1).values
    )
    ctx = dict(
        daily=daily,
        feat=feat,
        factors=factors,
        usable=usable,
        today=feat[f"{TARGET}_today"].values,
        actual=feat[TARGET].values,
        tr=(feat["date"] <= "2022-12-31").values,
        va=((feat["date"] > "2022-12-31") & (feat["date"] <= "2023-12-31")).values,
        Xb=feat[base_cols],
        Xa=with_actual[base_cols + MODEL_FEATURES],
        Xf=with_fc[base_cols + MODEL_FEATURES],
        base_cols=base_cols,
    )
    for n, fn in [(1, part1), (2, part2), (3, part3), (4, part4), (5, part5), (6, part6), (7, part7), (8, part8)]:
        if n in parts:
            fn(ctx)


if __name__ == "__main__":
    main()
