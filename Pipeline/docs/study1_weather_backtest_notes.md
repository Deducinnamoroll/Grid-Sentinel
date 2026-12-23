# Notes: ML/Study1/weather.py and ML/Study1/backtest.py

**weather.py:** turns `Dataset/weather_daily.csv` (or the day-ahead forecasts in `weather_forecast_d1.csv`) into national weather features; used by `predict.py` and both backtests
**backtest.py:** run by hand; tests weather, the 80% range and the comparison with Grid-India on the 2024 to 2026 test years
**Added:** 2026-12-23

---

## In plain English

Hot days push India's peak demand up and rainy days pull it down, and the forecast had no way to see either: it only knew past demand and the calendar. These scripts give it the weather, weighted by how much electricity each state uses, and test whether that helps when the model only has the weather *forecast* for the day it is predicting, as it would live. It does: the forecast's error falls by about a seventh.

## weather.py

- `state_weights()`: each state's share of energy met over 2019 to 2022, from `study3_states.csv`. Fixed weights, so the national series does not shift as one state grows.
- `national_weather(wx)`: the energy-weighted national value of each variable, plus cooling degree days (mean temperature above 24 C), heating degree days (below 18 C), and the Northern Region's mean temperature on its own, since the north has the widest swings between winter and summer. A date with any state missing is dropped rather than averaged over fewer states.
- `weather_features(feat, made_wx, target_wx)`: for each forecast row, the target day's weather (`wx_*_t`) and its change from the made day (`wx_*_chg`). In training both come from observed weather; when forecasting, the target day's comes from the day-ahead forecast.

## Results (backtest.py)

Train 2019 to 2022, validation 2023, test 2024-01-01 to 2026-12-21; forecast made from day D's data for day D+2; the same model settings and holiday correction as the live forecast. 1,063 test days (17 have no stored day-ahead weather forecast).

| Model | MAPE | Apr to Jun | Dec to Feb | 90th percentile error |
|---|---|---|---|---|
| Naive (made day's peak) | 2.97% | 3.21% | 2.16% | 6.65% |
| No weather | 2.35% | 2.79% | 1.66% | 4.96% |
| Observed weather (upper bound) | 1.82% | 1.96% | 1.40% | 3.91% |
| **Day-ahead forecast weather (now live)** | **1.88%** | **2.05%** | **1.36%** | **4.05%** |

Rerun 2026-12-23 with the live model as it now is: national and regional weather (`weather.MODEL_VARS`) and festival windows (`features.NATIONAL_WINDOWS`). With national weather only, and before 2020-03-24's zero maximum demand (a source error) was blanked, the forecast-weather arm read 2.02%; after the blanking, 1.94%.

The fair arm, forecast weather, gets almost all of the gain the observed weather allows, because a one-day-ahead weather forecast of a state's daily temperature is already good. The biggest gain is in the pre-monsoon summer, when air conditioning drives the peak. The most used weather features are the day-to-day change in cooling degree days and in feels-like maximum temperature.

80% ranges on the same days:

| Model / method | Coverage | Average width |
|---|---|---|
| No weather, quantile LightGBM | 78.8% | 9.1% of the actual |
| No weather, conformal (±4.1%) | 83.5% | 8.1% |
| Forecast weather, quantile LightGBM | 63.7% | 5.1% (too narrow, overconfident) |
| Forecast weather, conformal (±2.8%) | 78.5% | 5.7% |

Conformal ranges stay honest with either model; quantile models with weather do not. The live range is conformal (see `study1_predict_notes.md`).

Against Grid-India's published day-ahead error on the day's peak (719 days, 2024-01-20 to 2026-01-13, see `fetch_gridindia_forecast_notes.md`):

| Forecast | Mean | Median | Closer than NLDC on |
|---|---|---|---|
| NLDC day-ahead, as published | 2.40% | 1.90% | |
| Ours, no weather | 2.24% | 1.78% | 55% of days |
| Ours, forecast weather | 1.84% | 1.44% | 65% of days |

A Diebold-Mariano test (`paper_eval.py`) puts the gap well past chance (p below 0.0001); see `study1_paper_eval_notes.md`.

NLDC's forecast is made a day later than ours, with more information, and its error is self-reported, so read this as "on par with or slightly better than", not a clean win.

### Part 4: regions and states (`--areas`, added 2026-12-23)

The same base-against-forecast-weather test per area, each area's weather built from its own states:

| Area | Base MAPE | With weather |
|---|---|---|
| North | 4.06% | 3.39% |
| West | 2.52% | 2.35% |
| South | 3.67% | 3.37% |
| East | 3.90% | 3.11% |
| North-east | 5.17% | 4.57% |
| 22 states, median | 4.72% | 4.30% |

Weather helped all five regions and 19 of 22 states; Jharkhand (1.8% worse), Kerala (4.3%) and Madhya Pradesh (2.5%) were the exceptions. The conformal 80% range with weather covered a median 77% of days across areas.

### Part 5: state festivals (`--festivals`, added 2026-12-23)

Did not help; see "State festivals" in `study1_predict_notes.md`.

## Limits

- One point per state at its main load centre; see `fetch_weather_notes.md`.
- The day-ahead weather forecasts start in 2022, so the model trains on observed weather (2019 to 2022) and is fed forecasts live. The test above is exactly that setup, so the gap is already priced in.
- Areas get the same feature set as the nation (minus the north's own temperature), fitted per area; no per-area tuning.

## Usage

```
python ML/Study1/backtest.py              # national, parts 1 to 3
python ML/Study1/backtest.py --areas      # regions and states, part 4
python ML/Study1/backtest.py --festivals  # state festivals, part 5
```
