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

## Limits

- One point per state at its main load centre; see `fetch_weather_notes.md`.
- The day-ahead weather forecasts start in 2022, so the model trains on observed weather (2019 to 2022) and is fed forecasts live. The test above is exactly that setup, so the gap is already priced in.
- Regional and state forecasts do not use weather yet. Each would need its own weights; the national result says it is worth doing.

## Usage

```
python ML/Study1/backtest.py
```
