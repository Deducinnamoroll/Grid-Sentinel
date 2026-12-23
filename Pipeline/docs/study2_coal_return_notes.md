# Notes: ML/Study2/coal_return.py

**Runs:** by hand, about 15 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`, `study1_daily.csv`, `cea_outages_daily.csv`, `cea_coal_daily.csv`, `cea_hydro_daily.csv`
**Tests:** `tests/test_coal_return.py`
**Added:** 2026-12-24

---

## In plain English

In weeks when need stays high, coal covered much less of the extra in 2026 than in 2025 (see `study2_who_covers_notes.md`). This asks why. In 2025, coal units that had been off came back on in those weeks. In 2026 they almost stopped doing so. Units already running were worked harder, but that filled less than half the gap.

## The split, evenings, June to December, weeks high for their month

Coal output is available capacity times how hard it is used, so its response splits exactly into two parts. GW per extra GW of need:

| | 2025 | 2026 | Change |
|---|---|---|---|
| Coal | 0.83 | 0.51 | -0.32 (-0.45 to -0.15) |
| from units coming back | 0.61 | 0.05 | -0.56 (-0.75 to -0.32) |
| from working running units harder | 0.22 | 0.46 | +0.24 (+0.08 to +0.37) |
| Capacity out | -0.71 | -0.05 | +0.66 (+0.40 to +0.88) |

- **Mornings and nights agree:** the part from returning units changed by -0.49 and -0.48.
- **Days within a week:** units hardly come and go from day to day in either year (0.09 and 0.06), so coal's daily response stayed the same. That is why only the weekly part fell.
- **Checks:** the part from returning units also falls without December (-0.56) and with each month's own trend removed (-0.29, -0.48 to -0.08). In June to August alone it is -0.37, but the interval just reaches zero (-0.72 to +0.01).

## The other explanations

| Idea | What the data say |
|---|---|
| Running plants were at their limit | No. They ran at 87.4% of available capacity on the middle evening, against 88.1% |
| More water | No. Reservoirs were 51% full on average, against 72%, and hydro made less (24.9 GW against 28.4) |
| Fewer spare units | Fits. 35 GW was out on average, against 49, while need was 20 GW higher |
| Coal shortage | Cannot be ruled out. Short plants numbered 30 against 15 in June to August, and 78 against 15 later |

## Every half-year since 2019 (daily energy)

- From June to December, coal covered 0.82 to 0.98 of extra need in high weeks in each year from 2019 to 2025, and 0.68 in 2026, the lowest.
- The more capacity is out, the more comes back when need rises (rank correlation +0.76, p 0.001, 15 half-years; +0.73 without the last one).
- Coal covers more when more comes back (+0.56, p 0.031), but without 2026 this is not firm (+0.46, p 0.098).
- The one earlier half-year when almost nothing came back, January to May 2024, has the lowest coal figure before 2026 (0.74).
- How much is out does not by itself predict coal's response (+0.17, p 0.53).

## Limits

- The split is arithmetic. It shows where the fall happened, not what caused it.
- Our file has totals only. The reports themselves give a reason for each unit. On 9 September 2025, about 19 of 55 GW was listed as reserve shutdown, standby, low schedule or low demand ([report](https://npp.gov.in/public-reports/cea/daily/dgr/09-09-2025/dgr10-2025-09-09.pdf)), meaning able to run but not needed. Counting those units by day would test the explanation directly. **Not done yet.**
- Capacity out covers coal, lignite and nuclear together.
- Installed capacity is from the coal stock report, which starts in mid-2024, so the split itself cannot go further back.
- "Every half-year" is 15 points, with 2020 January to May missing.
