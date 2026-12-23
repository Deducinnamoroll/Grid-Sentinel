# Notes: ML/Study2/coal_morning.py

**Runs:** by hand, a few seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`, `Dataset/cea_coal_daily.csv`, `Dataset/cea_outages_daily.csv`
**Tests:** `tests/test_coal_morning.py`
**Added:** 2026-12-24

---

## In plain English

On winter mornings India's grid has to climb about 47 GW between the small hours and 8 am, before the sun helps. Coal used to do 70% of that climb. In December 2026 it did 45%. The climb itself was the same size; storage did the part coal no longer did.

Coal did not have an easier day, though. Its night output was higher, partly because storage was filling up then, and its midday low was the same, so the distance between its highest and lowest output grew.

## Results

First 22 days of December, climb from 01:00-04:45 to 07:00-08:45, in GW:

| | 2024 | 2025 | 2026 |
|---|---|---|---|
| Need (demand minus wind, solar and storage charging) | 46.8 | 45.8 | 47.5 |
| Coal and lignite | 33.0 (70%) | 32.0 (70%) | **21.5 (45%)** |
| Hydro | 11.7 | 13.7 | 12.8 |
| Storage | not published | not published | 11.8 |

Coal against its usual share, learned from earlier winter mornings (need explains 95% of coal's climb):

| Month | Gap | 95% interval |
|---|---|---|
| November 2026 | -0.4 GW | -2.4 to +1.0 |
| **December 2026** | **-10.7 GW** | **-14.7 to -7.3** |

**Check on a winter without published storage** (2025-26, learned from 2024-25): +5.7 in November, then +0.6, 0.0, -2.5 and +0.7. So the method can be off by up to 6 GW by itself. December 2026 is nearly twice that, and other time windows give the same fall (31.8 to 21.5, 36.7 to 24.7, 27.8 to 19.1 GW against December 2025).

Coal over the whole day in December: night 117, 125, 145 GW in 2024, 2025 and 2026; midday low 125, 120, 120; highest minus lowest 40, 43, 49.

## Was it the coal shortage instead?

Coal stocks fell to about a third of the required level in October 2026 and some 90 plants were critically short. That could also have held coal back, so it was tested. It does not explain the morning result:

- **Timing.** The shortage was worst in October, when coal's morning gap was not negative. The gap opened in late November and grew in December while stocks recovered.
- **Day by day** (67 days since 15 October), the gap grows 1.31 GW for each GW of storage (1.06 to 1.56) with the shortage taken into account, and 1.25 without. The number of critical plants adds nothing once storage is included (-0.03, interval -0.14 to +0.07).
- **Spare plant.** Coal capacity not in outage minus coal's morning high was 14.0 GW in December 2026, against 11.9 in 2025 and 13.6 in 2024. Outages here include some nuclear, and plants running low on fuel may not be listed.

Storage, season and time rose together this autumn, so 67 days cannot separate them fully. A slope above 1 also hints that something else moved with storage.

**The evening is different, and not claimed.** Coal's evening climb was also 9 to 14 GW below its usual share from September to December, but that started with the shortage, not with storage: in June to August storage already gave 6 to 9 GW and coal showed no gap.

## Predictions, fixed 2026-12-24 before the data existed

The exact limits are in the script, which judges them once the days are in.

| | Question | Result expected |
|---|---|---|
| A | Does coal's gap last through January and February 2027? | March 2027 |
| B | Is night charging seasonal, or does it stay in April and May 2027? | June 2027 |
| C | Is there more charging in June 2027 than in June 2026, the same season? | July 2027 |

B and C separate season from growth, which the data so far cannot. Report every result, whichever way it goes.

## Limits

- One December, 22 days. It compares winters and is not an experiment: fuel prices, plant outages and demand also changed.
- Once storage is taken out of need, less climbing by coal is partly arithmetic. The finding is that coal gave way and hydro did not.
- Last winter's need is too low if storage was already charging at night then (`study2_past_night_charging_notes.md`). Coal's own climb, 32.0 against 21.5 GW, does not depend on that.
- Higher coal output at night has several causes; this does not say how much is due to charging.
- "Coal" is the thermal column: coal and lignite together.

## Is it new?

Four searches on 2026-12-24 found models and commentary on storage easing coal's climb in India, but no measurement from operating data. Write "we found no earlier measurement".
