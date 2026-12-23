# Notes: Scrapings/fetch_weather.py

**Runs:** daily in `.github/workflows/daily_scrape.yml` ("Fetch weather"), before the Study 1 forecast
**Writes:** `Dataset/weather_daily.csv`, `Dataset/weather_forecast_d1.csv`
**Source:** [Open-Meteo](https://open-meteo.com/), free for non-commercial use under CC BY 4.0 ([terms](https://open-meteo.com/en/terms)); the dashboard footer and README credit it
**Added:** 2026-12-23

---

## In plain English

Temperature drives a lot of India's electricity demand: air conditioning in summer, heating and lighting on cold northern mornings. This script keeps a daily weather record for the 23 states that use about 97% of the country's electricity, and it also keeps what the weather was *forecast* to be one day earlier. The second file matters: a demand forecast made today can only use a weather forecast for tomorrow, so the model has to be tested on forecasts, not on the weather that later happened.

## Files

| File | Rows | Contents |
|---|---|---|
| `weather_daily.csv` | one per state per day, from 2018-12-01 | `tmax_c`, `tmean_c`, `tmin_c`, `app_tmax_c` (feels-like maximum), `rh_mean_pct`, `precip_mm`, `sw_rad_mj` (solar radiation), `wind_max_kmh`, plus `region` and `source` |
| `weather_forecast_d1.csv` | one per state per target day, from 2022 | the same columns, as forecast one day ahead |

`source` in `weather_daily.csv` is `archive` (Open-Meteo's historical archive, ERA5 reanalysis) or `forecast_api` (the forecast API's record of the last few days, used only until the archive catches up a few days later, then replaced).

`weather_forecast_d1.csv` is backfilled from Open-Meteo's previous-runs archive (`*_previous_day1` hourly variables, rebuilt into daily values; a day with missing hours is left out) and appended daily with tomorrow's forecast. A target day already logged keeps its first forecast, so a rerun cannot replace it with a better-informed later one.

## Decisions worth knowing

- **One point per state, at its main load centre** (Pune for Maharashtra, Lucknow for UP, and so on; the list is `STATES` in the script). That is an approximation: Maharashtra's coast and interior have different weather. More points per state would cost more API calls for an uncertain gain.
- **The 23 states** made up 97.4% of energy met over the year to 21 December 2026. Smaller states and entities (Goa, the north-east apart from Assam, industrial consumers) are left out.
- **Free-tier budget.** Open-Meteo allows 10,000 calls a day and 5,000 an hour, where a request counts as several calls when it covers many points or more than two weeks. A daily run is under 100. The one-off backfill is about 8,000, more than an hour's allowance, so it is resumable: it stops cleanly at the hourly limit (`RateLimited`) and `--backfill` again picks up where it stopped.
- **A failure never blocks the NLDC data.** The script exits non-zero on failure and the workflow step has `continue-on-error`; the forecast then runs without weather that day.

## Usage

```
python Scrapings/fetch_weather.py              # daily
python Scrapings/fetch_weather.py --backfill   # one-off, resumable
```
