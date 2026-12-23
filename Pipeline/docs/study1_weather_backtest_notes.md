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
| No weather (the previous live model) | 2.35% | 2.71% | 1.67% | 4.98% |
| Observed weather (upper bound) | 1.97% | 2.05% | 1.43% | 4.16% |
| **Day-ahead forecast weather (now live)** | **2.02%** | **2.14%** | **1.42%** | **4.18%** |

The fair arm, forecast weather, gets almost all of the gain the observed weather allows, because a one-day-ahead weather forecast of a state's daily temperature is already good. The biggest gain is in the pre-monsoon summer, when air conditioning drives the peak. The most used weather features are the day-to-day change in cooling degree days and in feels-like maximum temperature.

80% ranges on the same days:

| Model / method | Coverage | Average width |
|---|---|---|
| No weather, quantile LightGBM | 82.8% | 9.3% of the actual |
| No weather, conformal (±4.0%) | 82.7% | 8.0% |
| Forecast weather, quantile LightGBM | 64.5% | 5.3% (too narrow, overconfident) |
| Forecast weather, conformal (±3.1%) | 78.2% | 6.2% |

Conformal ranges stay honest with either model; quantile models with weather do not. The live range is conformal (see `study1_predict_notes.md`).

Against Grid-India's published day-ahead error on the day's peak (719 days, 2024-01-20 to 2026-01-13, see `fetch_gridindia_forecast_notes.md`):

| Forecast | Mean | Median | Closer than NLDC on |
|---|---|---|---|
| NLDC day-ahead, as published | 2.40% | 1.90% | |
| Ours, no weather | 2.25% | 1.74% | 55% of days |
| Ours, forecast weather | 1.93% | 1.51% | 62% of days |

NLDC's forecast is made a day later than ours, with more information, and its error is self-reported, so read this as "on par with or slightly better than", not a clean win.

### Part 4: regions and states (`--areas`, added 2026-12-23)

The same base-against-forecast-weather test per area, each area's weather built from its own states:

| Area | Base MAPE | With weather |
|---|---|---|
| North | 4.23% | 3.32% |
| West | 2.65% | 2.52% |
| South | 3.71% | 3.46% |
| East | 3.84% | 3.16% |
| North-east | 5.19% | 4.53% |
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
