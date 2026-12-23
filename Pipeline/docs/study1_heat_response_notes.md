# Notes: ML/Study1/heat_response.py

**Runs:** by hand, a few seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/weather_daily.csv`
**Tests:** `tests/test_heat_response.py`
**Added:** 2026-12-23

---

## In plain English

In April to June, each extra degree of average temperature went with 3.45 GW more peak demand in 2019 and 7.33 GW more in 2026. As a share of demand it hardly changed: about 3% per degree. So heat matters more in GW mainly because demand itself has grown.

## Results, April to June (same weekday, one week apart)

| Year | GW per degree C (95%) | % per degree C (95%) | Days |
|---|---|---|---|
| 2019 | 3.45 (2.72 to 4.18) | 2.11 (1.62 to 2.60) | 85 |
| 2020 | 4.72 (3.37 to 6.06) | 3.19 (2.48 to 3.90) | 69 |
| 2021 | 2.75 (1.41 to 4.09) | 1.68 (0.78 to 2.58) | 91 |
| 2022 | 5.53 (4.24 to 6.82) | 2.80 (2.10 to 3.49) | 91 |
| 2023 | 5.96 (4.88 to 7.04) | 3.01 (2.46 to 3.57) | 88 |
| 2024 | 6.23 (4.95 to 7.51) | 2.78 (2.24 to 3.32) | 91 |
| 2025 | 6.74 (5.00 to 8.48) | 3.07 (2.24 to 3.89) | 87 |
| 2026 | 7.33 (5.76 to 8.90) | 3.08 (2.49 to 3.66) | 91 |

Trend: +0.41 GW a year (p 0.0005; +0.45 without 2020). In percent: +0.04 points a year (p 0.43), no clear change. July to September also rises in GW (+0.70 a year, p 0.0002), but its yearly values jump about, since rain and heat move together. October and November show no clear pattern.

## Not a new finding

The IEA has published the main result: 7 GW per degree in 2024, twice the 2019 level ([commentary](https://www.iea.org/commentaries/staying-cool-without-overheating-the-energy-system)). Our 3.45 and 6.23 agree with it, which supports the weather and demand data. What this adds is an interval for each year and the steady percentage.

## Limits

Association, not cause. One national temperature stands in for the whole country. A straight line per degree is assumed within a season.
