# Notes: ML/Study2/rule_change_2022.py

**Runs:** by hand, a few seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study1_daily.csv`, `Dataset/study3_states.csv`
**Tests:** `tests/test_rule_change_2022.py`
**Added:** 2026-12-24

---

## In plain English

States and power plants pay when they draw or supply power off schedule. That charge used to depend on grid frequency, which gave everyone a reason to help when frequency was off. On 5 December 2022 new rules removed the link. The time frequency spent in its normal band then fell more than around any other date in our eight years of data. An interim order brought a link back on 8 February 2023, and frequency improved within weeks, but it took until July to return to its earlier level.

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
| No link, 5 December 2022 to 7 February 2023 | -16.4 (-19.5 to -13.3) | -17.4 (-20.4 to -14.4) |
| Link brought back, to June 2023 | -6.8 (-8.6 to -4.9) | -8.4 (-10.9 to -6.0) |
| July 2023 to June 2024 | +0.4 (-1.3 to +2.1) | -5.3 (-9.1 to -1.4) |

So restoring a link was followed by a bit over half of the loss coming back. Plain monthly averages: 77% in November 2022, 57% in December, 65% in February 2023, 68% in June, 75% in July.

**States.** As a group they drew 0.13% less energy than scheduled before the change and 0.55% less after it. 17 of the 24 larger states moved that way (Wilcoxon p 0.001). Across the same weeks a year earlier, 5 of 23 did. A median shift that low appears on 4 of 177 other dates. When frequency recovered, around 10 July 2023, the states moved back: 18 of 24 drew more against schedule than before. Drawing less than scheduled leaves spare power on the grid, which fits frequency rising above the band.

**But state drawal is only part of the story.** Week by week, time in the band and net drawal are weakly related (correlation +0.30, and lower for week-to-week changes). The regulator's committee also found very little correlation between deviation and frequency in its sample weeks. It noted that generator control settings differed clearly before and after the new rules (page 48), a second possible route that our data cannot test.

**What may have ended it.** The committee says market-based tertiary reserves started on 1 June 2023 (page 54). Frequency recovered about six weeks later. This is a lead, not a finding.

## What was known, and what is ours

- **Known:** the regulator, CERC, reported the worsening itself. Its order of 6 February 2023 ([PDF](https://cercind.gov.in/2023/orders/1-SM-2023.pdf), page 2) gives about 75 to 80% of time in the band before, about 54% from 5 to 26 December, and about 60% after its first correction. Its expert committee ([report](https://www.cercind.gov.in/2024/reports/DSM-Expert-Committee-Report-Final-with-Appendix.pdf), section 5) plotted frequency from January 2022 to March 2023 and studied sample weeks of drawal against frequency. Always credit both.
- **Ours, as far as we found:** the comparison with every other date in eight years, the size with season and demand held constant, how long recovery took, how much stayed lost after the link came back, and the count of states against a year earlier. Two searches on 2026-12-24 found no paper that treats the change as a natural experiment.
- We read the order's frequency sections and part of the committee's sections 4 to 6 (pages 22 to 24, and the start of pages 32 to 57). Read those pages in full before submission.

## Limits

- One event in one country, with nothing to compare it with. The new rules also changed how the charge was priced, and new reserve services started around the same time, so the effect belongs to the whole package, not to the link alone.
- A first correction on 26 December 2022 capped the charge, so the first period is not one steady set of rules.
- The last period depends on which years are used for comparison (+0.4 or -5.3), so do not claim a full or a partial recovery.
- State figures are daily totals. They cannot show whether states drew less at the moments when frequency was high.
