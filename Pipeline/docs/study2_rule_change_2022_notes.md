# Notes: ML/Study2/rule_change_2022.py

**Runs:** by hand, a few seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/study3_states.csv`
**Tests:** `tests/test_rule_change_2022.py`
**Added:** 2026-12-24

---

## In plain English

States and power plants pay when they draw or supply power off schedule. That charge used to depend on grid frequency, which gave everyone a reason to help when frequency was off. On 5 December 2022 new rules removed the link. The time frequency spent in its normal band then fell more than around any other date in our eight years of data. Orders brought a link back in two steps, on 28 December 2022 and 8 February 2023. Frequency improved after each one, and returned to its earlier level in July.

## Results

**The break.** Share of the day at 49.90 to 50.05 Hz, 28 days after 5 December 2022 minus 28 before:

| | Change | As large on any other date? |
|---|---|---|
| In the normal band | -20.4 points | 0 of 2,792 |
| Above it | +14.4 | 0 of 2,792 |
| Below it | +6.0 | 122 of 2,792 |

The windows overlap, so the 2,792 dates hold only about 50 independent comparisons. Two harder checks agree:

- **No date given.** Searching every day for the largest fall finds 4 and 5 December 2022 first.
- **Known causes removed.** After taking out what season, demand, shortage, renewables, hydro and outages predict, the fall is 19 points and the next largest change on any other date is under 9.

**With season, trend, demand, shortage, renewables, hydro and outages held constant** (time in the band, points):

| Period | Days from 2019 to mid-2026 | Days from mid-2021 to mid-2024 |
|---|---|---|
| No link, 5 to 27 December 2022 | -21.4 (-23.3 to -19.5) | -21.6 (-23.9 to -19.2) |
| Link outside the band only, 28 December 2022 to 7 February 2023 | -13.6 (-15.5 to -11.8) | -14.9 (-17.4 to -12.3) |
| Fuller link, 8 February to June 2023 | -6.7 (-8.5 to -4.9) | -8.2 (-10.6 to -5.8) |
| July 2023 to June 2024 | +0.4 (-1.3 to +2.1) | -4.8 (-8.7 to -1.0) |

So each time part of the link returned, part of the loss came back, and about two thirds of it had by June. Plain monthly averages: 77% in November 2022, 57% in December, 65% in February 2023, 68% in June, 75% in July.

**Time in the band recovered in two steps that match the orders.** From 5 December to 30 June, with known causes removed:

- Two steps on the rule dates (+7.6 and +6.6 points) fit better than a steady recovery or one that slows (BIC 1278 against 1311 and 1300; lower is better). Add a slowing trend and the steps keep their size (+7.1 and +6.3) while the trend adds nothing (p 0.79).
- Given no dates, the best pair of steps out of 15,931 is 28 December, the exact day, and 13 February, five days after the second order. The real pair ranks 13th.
- Two rises of 6 points or more at the same spacing appear in 0 of 2,052 other windows of that length. Those windows overlap and hold only about 10 independent ones.

**A sharper test gave a mixed answer.** The December order acted mostly on high frequency and the February one on both sides, so time above the band should have fallen first and time below it only after February.

| 28 days after minus 28 before, points | 28 December | 8 February |
|---|---|---|
| Above the band | -2.9 | -2.4 |
| Below the band | +0.4 | -2.5 |

As measured, it went that way. But with known causes removed both sides fell at both dates (above -5.0 and -4.9, below -2.5 and -1.7), and for time above the band alone a gradual recovery fits better than steps (BIC 1323 against 1333). So say that total time in the band rose in steps on those dates. Do not say that each rule fixed its own side.

**States.** As a group they drew 0.13% less energy than scheduled before the change and 0.55% less after it. 17 of the 24 larger states moved that way (Wilcoxon p 0.001). Across the same weeks a year earlier, 5 of 23 did. A median shift that low appears on 4 of 177 other dates. When frequency recovered, around 10 July 2023, the states moved back: 18 of 24 drew more against schedule than before. Drawing less than scheduled leaves spare power on the grid, which fits frequency rising above the band.

**But state drawal is only part of the story.** Week by week, time in the band and net drawal are weakly related (correlation +0.30, and lower for week-to-week changes). The regulator's committee also found very little correlation between deviation and frequency in its sample weeks. It noted that generator control settings differed clearly before and after the new rules (page 48), a second possible route that our data cannot test.

**What may have ended it is not known.** Market-based tertiary reserves started on 1 June 2023, about six weeks before frequency recovered, but the committee reports very few bids (pages 14 and 54), so they are an unlikely cause.

## The next rule change: no visible jump (added 2026-12-24)

From 16 September 2024 the charge follows frequency in fine steps, 0.01 Hz at a time, for sellers and buyers ([regulations](https://cercind.gov.in/regulations/194-GAZ.pdf), pages 7 and 11). A link already existed by then. Time in the band rose 3.1 points in 28 days as measured, and 1.2 with known causes removed. Changes that large are common (1,875 of 2,799 other dates). Over 56 days: +4.1 and +2.7.

This is not proof of no effect. A rise had to pass about 5 points to stand out, so a smaller one could be hidden. It does fit a simple reading: losing the link did far more than refining it.

## What the orders did

| From | Change | Source |
|---|---|---|
| 5 December 2022 | Charge no longer depends on frequency. On the same day automatic secondary reserves moved to a new scheme | Order 1/SM/2023; committee report, page 52 |
| 28 December 2022 | Charge capped at Rs 12 a unit. Outside the band it depends on frequency again: at 50.05 Hz or above, no pay for supplying more or drawing less than scheduled; at 49.90 Hz or below, higher pay for supplying more | [Order 16/SM/2022](https://cercind.gov.in/2022/orders/16-SM-2022.pdf), page 6 |
| 8 February 2023 | Link on both sides, for buyers and sellers, starting closer in (below 49.95 or above 50.03 Hz), stronger outside 49.90 to 50.05 | [Order 1/SM/2023](https://cercind.gov.in/2023/orders/1-SM-2023.pdf), pages 11 and 12 |

## What was known, and what is ours

- **Known:** the regulator, CERC, reported the worsening itself. Its order of 6 February 2023 ([PDF](https://cercind.gov.in/2023/orders/1-SM-2023.pdf), page 2) gives about 75 to 80% of time in the band before, about 54% from 5 to 26 December, and about 60% after its first correction. Its expert committee ([report](https://www.cercind.gov.in/2024/reports/DSM-Expert-Committee-Report-Final-with-Appendix.pdf), section 5) plotted frequency from January 2022 to March 2023 and studied sample weeks of drawal against frequency. For that committee Nicholas Ryan (Yale) analysed 29 August 2022 to 16 April 2023 (pages 28 to 31): fluctuations rose, deviations gave little balancing (about 194 MW per 0.1 Hz), and one-sided prices rewarded leaving schedule. This is the closest earlier analysis we found; we found no published paper of it. Always credit all three.
- **Ours, as far as we found:** the comparison with every other date in eight years, the size with season and demand held constant, the recovery in two steps on the dates the link returned, and the count of states against a year earlier. Two searches on 2026-12-24 found no paper that treats the change as a natural experiment.
- Read: both orders and the committee report to page 70. Its appendices (pages 71 to 247) are not read.
- Our daily figures match the ones in the order for 5 to 20 December to 0.01 points.

## Limits

- One event in one country, with nothing to compare it with. The new rules also changed how the charge was priced, and new reserve services started around the same time, so the effect belongs to the whole package, not to the link alone.
- The December order also capped the price, so a step cannot be put down to the frequency link alone.
- The last period depends on which years are used for comparison (+0.4 or -4.8), so do not claim a full or a partial recovery.
- State figures are daily totals. They cannot show whether states drew less at the moments when frequency was high.
