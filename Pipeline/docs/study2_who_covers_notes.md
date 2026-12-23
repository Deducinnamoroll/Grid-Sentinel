# Notes: ML/Study2/who_covers.py

**Runs:** by hand, about 30 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`
**Tests:** `tests/test_who_covers.py`
**Added:** 2026-12-24

---

## In plain English

Some days need more power than others in the same month. This asks which plants supply the extra. Coal does most of it. In weeks when need stays high it does much less than a year ago, and hydro and gas do more. From one day to the next, little has changed. Storage does almost none.

## Results, 1 June to 22 December, evenings (18:00 to 23:00)

GW added for each extra GW of need, with 95% intervals, and the source's plain share of supply:

| | 2025 | 2026 | Share of supply, 2026 |
|---|---|---|---|
| Coal | 0.79 (0.75 to 0.84) | 0.61 (0.52 to 0.71) | 81% |
| Hydro and storage | 0.11 (0.06 to 0.16) | 0.23 (0.17 to 0.29) | 14% |
| of which storage | not published | 0.01 (0.01 to 0.02) | 2% |
| Gas | 0.09 (0.06 to 0.12) | 0.17 (0.12 to 0.21) | 2% |

- **Change in a year:** coal -0.19 (-0.28 to -0.07), hydro and storage +0.12 (+0.04 to +0.20), gas +0.08 (+0.02 to +0.13).
- **Mornings and nights** move the same way for coal: -0.13 (-0.23 to -0.03) and -0.12 (-0.24 to 0.00).
- **It is not weekends:** Mondays to Fridays alone give coal 0.79 and 0.58.

## Weeks against days (added 2026-12-24)

The usual method abroad compares one hour with the next (Hawkes 2010; Siler-Evans and others 2012). Comparing one day with the next gave coal 0.76 and 0.72, a far smaller fall than the table above. So need was split into weeks that run high for their month and days that run high for their week:

| Evening, coal | 2025 | 2026 | Change |
|---|---|---|---|
| Weeks high for their month | 0.83 | 0.51 | -0.32 (-0.45 to -0.15) |
| Days high for their week | 0.75 | 0.70 | -0.05 (-0.19 to +0.06) |
| Difference between the two | | | -0.27 (-0.44 to -0.05) |

- **Hydro with storage** went from 0.07 to 0.30 between weeks and stayed at 0.17 within them. **Gas** went from 0.07 to 0.20 between weeks, 0.11 to 0.13 within.
- **Mornings** agree: coal 0.96 to 0.75 between weeks, 0.86 to 0.83 within. **Nights** lean the same way, but the interval reaches zero.
- **Checks.** Coal's fall between weeks holds with each month's own trend removed (-0.20, -0.30 to -0.07), in June to August alone (-0.23, -0.43 to -0.05) and without December (-0.34, -0.47 to -0.16).
- **Weaker part.** That weeks changed more than days is not certain once the trend is removed (-0.14, -0.27 to +0.01) or in June to August (-0.14, -0.37 to +0.10).

**How to say it:** coal covers less of long stretches of high need; its reply from day to day shows no clear change. The 0.79 to 0.61 figure mixes the two. An earlier version of the README gave only that figure. Why this happened is not known: possible reasons are more water, plants already near full output, or gas bought ahead for hot weeks.

## After low frequency

For each 0.1 Hz that frequency reads low, sources add little in the next 15 minutes (2026): hydro 43 MW, coal 27 (interval includes zero), gas 11, storage 9, and storage charging drops by 5. In 2025 coal added 119. Anything plants do within seconds is already in the reading, so this is not a measure of automatic control. Relative to its size storage answers about as much as hydro does, so do not say storage ignores frequency.

## Is it the coal shortage?

Only in part, and December weakens the claim. Coal's evening share was 0.80 in June to August 2025 and 0.65 a year later, before the shortage of September. It was 0.79 and 0.58 in September to November. In December it was 0.81 and 0.79, no real change. So write "lower from June to November 2026", not "coal has stopped balancing the grid".

## Limits

- Demand met is what was supplied. On short evenings the need itself was cut, which can lower any source's share.
- Two years only, and hydro depends on each year's rain.
- Storage output was not published in 2025 and probably sat inside hydro, so only the two together are compared across years.
- Storage is limited by the energy it holds, so a low share is partly physical.

## The link between the findings

"India's grid follows the clock" was tested as one theme for all findings and dropped. The average clock pattern of the month explains 74% of coal's quarter-hour changes and 64% of storage's, so being clock-like does not set storage apart. Who answers when need changes does.

One search on 2026-12-24 found no earlier estimate of this kind for India. EAC-PM Working Paper 53 (July 2026, [PDF](https://eacpm.gov.in/wp-content/uploads/2026/07/2026.07.03_Working_Paper_Current.pdf)), read in full, uses the same 15-minute data. It shows hydro moving with net load on one day, 21 May 2026 (19 to 29 GW between 17:00 and 20:00, page 12), and says hydro covers what coal cannot. It gives no share per GW of need and no change between years for any source. Credit it for the hydro point. Its net load leaves wind out; ours does not.
