# Notes: ML/Study2/storage_timing.py

**Runs:** by hand, a few seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv` (through `storage_demand.py`)
**Tests:** `tests/test_storage_timing.py`
**Added:** 2026-12-24

---

## In plain English

India's storage runs by the clock, and the clock is set quite well. On evenings when the grid needs much more, storage gives hardly any more. Since mid-November about 3 GW has been switched on between 17:00 and 17:15 every evening. Still, it cut the evening's highest need by 84% of the most its energy and power allowed. A simple plan based on last week's evenings would have cut 0.7 GW more with the same energy.

## Results (2026-06-01 to 2026-12-22)

- **Need or clock?** Compared within each month, the fifth of evenings with the highest need had 24.1 GW more need than the lowest fifth, and 0.35 GW more discharge.
- **The step at 17:15.** 3.1 GW on average, between 1.9 and 4.0 on all 37 days since 15 November.
- **The clock follows the season.** Discharge usually passes 2 GW at 19:30 in June, 18:00 in September and 16:30 in December, as sunset gets earlier.

Cut in the evening's highest need, in GW:

| | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|
| As run | 3.48 | 3.45 | 4.36 | 4.27 | 5.13 | 6.82 | 8.08 |
| Plan from last week's evenings | 4.27 | 3.97 | 5.35 | 4.74 | 5.77 | 7.56 | 8.83 |
| Best with hindsight | 4.47 | 4.68 | 5.59 | 5.32 | 5.80 | 7.56 | 8.83 |
| As run, share of best | 78% | 74% | 78% | 80% | 88% | 90% | 91% |

Over 195 days: 5.01 GW as run, 5.98 at best. Last week's plan adds 0.70 GW (0.56 to 0.81) and is better on 91% of days. It uses only evenings up to two days before.

## Limits

- The two other schedules ignore how fast plants can change output, network limits, contracts and reserves, and they know the energy available that evening. Read 0.7 GW as an upper bound on what better timing could give.
- Storage has a fixed amount of energy a day, so it cannot give much more on a hard evening. The rigidity is partly physical.
- Lowering the peak may not be the owners' aim. Many tenders fix the hours of supply in advance.
- Published discharge seems to include river water in August to October.

## Is it new?

Two searches on 2026-12-24 found tenders with fixed hours and simulation studies, but no comparison of how India's storage ran with how it could have run. Write "we found no earlier comparison".
