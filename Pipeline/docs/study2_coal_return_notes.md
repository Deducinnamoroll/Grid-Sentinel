# Notes: ML/Study2/coal_return.py

**Runs:** by hand, about 15 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`, `study1_daily.csv`, `cea_outages_daily.csv`, `cea_coal_daily.csv`, `cea_hydro_daily.csv`, and `ML/Study2/outage_reasons_daily.csv` (made by `ML/Study2/fetch_outage_reasons.py`)
**Tests:** `tests/test_coal_return.py`, `tests/test_outage_reasons.py`
**Added:** 2026-12-24

---

## In plain English

In weeks when need stays high, coal covered much less of the extra in 2026 than in 2025 (see `study2_who_covers_notes.md`). This asks why. In 2025, coal units that had been off came back on in those weeks. In 2026 they almost stopped doing so. Units already running were worked harder, but that filled less than half the gap. The units that came back in 2025 had mostly been standing by because nobody needed them, and in 2026 very few were left standing by. Reports for 2023 and 2024 show this is only part of the story: see "Four years".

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
| Fewer spare units | Yes, see the next section |
| Coal shortage | Not through closed units: those listed as short of coal were 1.1 GW in 2025 and 0.4 in 2026 |

## Why units were out (added 2026-12-24)

The authority's daily report gives a reason for each unit. 410 reports, 1 June to 22 December of 2025 and 2026, were read first and each unit sorted by its reason. The sorting rules were written before any 2026 file was opened.

| GW out on average | 2025 | 2026 |
|---|---|---|
| Spare: reserve shutdown, standby, low schedule, low demand | 11.9 | 2.8 |
| Short of coal, or saving it | 1.1 | 0.4 |
| Planned work | 13.3 | 10.0 |
| Listed as broken down | 21.0 | 20.7 |
| The same without Tata's Mundra plant | 17.6 | 20.3 |
| Out for over a year | 2.0 | 1.5 |

- **Spare units are the ones that came back.** For each extra GW in high weeks, spare capacity fell by 0.58 GW in 2025 and 0.18 in 2026, a change of 0.40 (0.16 to 0.56). In June to August alone, before the worst of the coal shortage: 0.41 (0.18 to 0.65). Mornings and nights agree (0.42 and 0.43). With each month's own trend removed it is 0.28, but the interval just reaches zero (-0.02 to 0.49).
- **Breakdowns added a little:** a change of 0.14 (0.01 to 0.30), which is gone once trends are removed.
- **Correction, 2026-12-24.** We first wrote that breakdowns were the same in both years. That was wrong. Tata's 4 GW Mundra plant was shut from July 2025 to March 2026 but is listed as broken down for all of it. Without it, breakdowns were about 3 GW higher in 2026.
- **There was nothing left to call.** In the third of weeks with the highest need, 1.1 GW was spare in 2026, against 9.5 in 2025. Spare capacity was under 3 GW on 71% of days, against 7%.
- **November 2026 is a check inside the year.** Need fell, spare capacity rose to 8.3 GW, and coal's response between weeks returned to 0.81. October had 1.4 GW spare and a response of 0.34.
- **December 2026 does not fit as neatly:** 1.4 GW spare, yet a response of 0.91. Need was 20 GW lower than in October, so running units probably had room. Months hold only four or five weeks, and across all 14 months spare capacity and coal's response are not clearly related (rank correlation +0.21, p 0.47).

**How to say it:** see the end of "Four years". The first wording, that coal answered less because standby was used up, rested on two years and was too strong.

Checks on the data: the totals match `cea_outages_daily.csv`, read by a different program, on all 409 shared days to within 1 MW. For 2023 and 2024 they match on all 408 days. The portal has no file for 19 June and 6 September 2024.

## Four years (added 2026-12-24)

Two years cannot show a pattern, so 408 more reports, June to December of 2023 and 2024, were read. Evening readings do not go back that far, so this uses daily energy. Three predictions were written down before any of these reports was opened. **All three failed.**

| Prediction | Result |
|---|---|
| Standby averaged over 6 GW in 2023 and 2024 | No: 5.0 and 5.1 |
| Standby fell by 0.4 to 0.8 GW per extra GW in high weeks | No: 0.31 and 0.25 |
| Coal's response rises steadily with the month's average standby | Not shown: +0.015 per GW, -0.004 to +0.064 |

| June to December, weeks | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Need, GW | 164 | 168 | 164 | 176 |
| Standing by, GW | 5.0 | 5.1 | 11.9 | 2.8 |
| Days with under 3 GW standing by | 39% | 31% | 7% | 71% |
| Coal per extra GW | 0.90 | 0.90 | 0.98 | 0.68 |
| Capacity coming back per extra GW | 0.38 | 0.37 | 0.73 | 0.06 |
| of which from standby | 0.31 | 0.25 | 0.64 | 0.19 |

- **2026 does stand out.** Coal's response was lower than in each earlier year (by 0.23, 0.22 and 0.30, every interval clear of zero), and so was the capacity coming back.
- **2025 stands out too,** with twice the usual standby. Comparing only 2025 with 2026 made standby look like the whole reason.
- **Against 2023 and 2024 standby is a small part:** 0.12 and 0.06 of about 0.32, with intervals that include zero. Against 2024 the larger part is broken units, which came back in high weeks then (0.13) and did not in 2026 (0.19 difference, 0.07 to 0.31).
- **A shortage of standby does go with a weaker response.** After a week with under 3 GW standing by, coal covered 0.71 (43 weeks), against 0.97 in other weeks (74), a gap of -0.27 (-0.40 to -0.13). The 3 GW limit was already in use before the new reports were opened, but this test was thought of after the predictions failed. Limits of 2, 4 and 5 GW give -0.25, -0.25 and -0.24. Without 2026 the gap is -0.19 (-0.40 to +0.02), so the earlier years alone do not settle it.
- **Slow change within months matters.** With each month's own trend removed, coal's response in 2026 is 0.87, much like 2023 (0.86), and the gap after low standby shrinks to -0.10 (-0.19 to -0.01). Part of the fall in 2026 is need and coal drifting apart over a month, not week to week.

**How to say it now:** coal answered long stretches of high need less in 2026 than in any of the three years before, because units that were out did not come back. Very little was standing by, and coal answers less after weeks like that, but low standby alone does not explain the whole change.

## Could government orders explain it? (added 2026-12-24)

Not by calling these plants off standby. Three measures were found for 2026:

| Measure | Dates | Why it does not explain the fall in standby |
|---|---|---|
| Tata's Mundra plant ordered to run ([report](https://psuwatch.com/newsupdates/govt-extends-section-11-directions-for-tata-powers-mundra-icb-plant-to-december-31)) | 1 April to 31 December | It was never counted as standby in 2025, but as broken down |
| Planned maintenance put off ([report](https://www.goodreturns.in/news/india-delays-thermal-plant-maintenance-to-add-10000-mw-for-summer-peak-011-1501681.html)) | April to June | Over before July |
| 112 factory-owned coal plants ordered to run ([report](https://powerline.net.in/news/mop-directs-captive-coal-plants-to-maximise-generation-till-december-2026-12583513)) | 1 October to 31 December | Began after September, and few such plants are in these reports |

- **July to September falls between them** and shows the change most strongly. Spare capacity averaged 8.5 GW in 2025 and 2.1 in 2026. For each extra GW in high weeks it fell by 0.76 GW and 0.11, a change of 0.65 (0.35 to 0.85). Mundra was still under its order then.
- **Without any plant built for imported coal** the change is 0.39 (0.17 to 0.54), against 0.40 with them. Spare capacity outside those plants fell from 10.4 GW to 2.0.
- More supply from ordered plants should leave more units on standby, not fewer. So the orders probably hid part of the fall.

What remains is higher need, about 20 GW more in the evening. That is the likely reason, not a proven one.

## Every half-year since 2019 (daily energy)

- From June to December, coal covered 0.82 to 0.98 of extra need in high weeks in each year from 2019 to 2025, and 0.68 in 2026, the lowest.
- The more capacity is out, the more comes back when need rises (rank correlation +0.76, p 0.001, 15 half-years; +0.73 without the last one).
- Coal covers more when more comes back (+0.56, p 0.031), but without 2026 this is not firm (+0.46, p 0.098).
- The one earlier half-year when almost nothing came back, January to May 2024, has the lowest coal figure before 2026 (0.74).
- How much is out does not by itself predict coal's response (+0.17, p 0.53).

## Limits

- The split is arithmetic. It shows where the fall happened, not what caused it.
- Reasons are what plants report, and a plant may prefer one word to another. A plant short of coal can also run at part load, which these reports do not show. Running units were used as hard as in 2025, so this looks small.
- Reasons cover June to December of two years only.
- One search on 2026-12-24 found no published figure for standby capacity in 2026.
- Two ministry documents on the orders and the press release on maintenance refused our request (error 403), so dates come from news reports, and the list of imported-coal plants is our own. One search summary says the older order for all such plants ended on 30 June 2025, which we could not confirm.
- Capacity out covers coal, lignite and nuclear together.
- Installed capacity is from the coal stock report, which starts in mid-2024, so the split itself cannot go further back.
- "Every half-year" is 15 points, with 2020 January to May missing.
