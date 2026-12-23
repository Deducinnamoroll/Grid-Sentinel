# Notes: ML/Study2/storage_demand.py

**Runs:** by hand, about 2 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`, `Dataset/study1_daily.csv`
**Tests:** `tests/test_storage_demand.py`
**Added:** 2026-12-23

---

## In plain English

Part of India's reported peak demand is now storage filling up. Grid-India counts pumping and battery charging inside "demand met". Most charging happens between 08:00 and 17:00, and that is now also when demand usually peaks: mostly around 15:00 in summer and around 09:00 in November and December. Taking it out lowers the daily peak by 1.6 GW on average in June 2026 and by 4.5 GW (2.1%) in November. That is more than the average error of our own two-day-ahead forecast (1.69% in the backtest).

By December storage was also charging in the middle of the night, which it hardly did in June. It probably did so last winter too, before the figures were published (see `study2_past_night_charging_notes.md`), so this looks partly seasonal.

## Results (203 days, 2026-06-01 to 2026-12-22)

| Month | Reported peak | Without charging | Difference (95% interval) | Share | Peak in solar hours, reported and without |
|---|---|---|---|---|---|
| June | 249.6 GW | 248.0 GW | 1.55 GW (1.35 to 1.79) | 0.6% | 77%, 77% |
| July | 243.5 | 242.1 | 1.40 (0.56 to 2.38) | 0.6% | 50%, 33% |
| August | 243.2 | 241.3 | 1.90 (1.08 to 2.76) | 0.8% | 68%, 61% |
| September | 246.6 | 244.1 | 2.46 (1.29 to 3.43) | 1.0% | 87%, 80% |
| October | 240.7 | 238.1 | 2.52 (2.24 to 3.10) | 1.1% | 100%, 94% |
| November | 221.8 | 217.4 | **4.49 (4.37 to 4.60)** | **2.1%** | 100%, 86% |
| December (22 days) | 241.3 | 239.6 | 1.69 (1.12 to 2.23) | 0.7% | 100%, 100% |

- The same with hourly averages instead of single 15-minute readings: 1.56 GW in June, 4.56 in November, 1.96 in December.
- December is lower because charging starts later in the morning, after the 09:00 peak, and part of it moved to the night.
- The time of the peak moves by more than an hour on 17% of days.
- **When it charges.** 30 GWh a day in June, 66 in December. The share taken between 22:00 and 06:00 went from 1% to 41%. The average between 01:00 and 04:00 rose from about 1 GW on 10 November to about 8 GW on 21 December. Coal and lignite made 85% of power while storage charged at night in December.
- **One cycle a day in summer, two in winter.** Energy moved per day, in GWh:

  | | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
  |---|---|---|---|---|---|---|---|
  | Charged 00:00 to 05:00 | 0.2 | 1.2 | 1.8 | 1.0 | 2.7 | 8.3 | 24.8 |
  | Given back 05:00 to 10:00 | 1.2 | 1.8 | 5.1 | 5.3 | 6.0 | 9.9 | 21.9 |
  | Charged 08:00 to 17:00 | 27.9 | 29.5 | 32.7 | 32.6 | 39.2 | 41.1 | 38.4 |
  | Given back 17:00 to 24:00 | 15.1 | 17.0 | 23.6 | 24.2 | 27.9 | 30.6 | 34.0 |

  In summer storage filled at midday and emptied in the evening. By December it also filled overnight and emptied into the morning peak. That fits winter, when demand has a morning and an evening peak with solar between them: the morning climb of demand minus wind and solar was 50 GW in December against 1 GW in June.
- **The record itself.** India's highest peak is 270.8 GW on 21 May 2026, 0.6 GW above 16 July (270.2). On 16 July storage charging raised the peak by 2.2 GW; for 21 May charging was not published. The gap between the two days is smaller than the effect of storage, so which day had the higher demand without storage is not known.
- **More power more than more hours.** Daily charging grew 2.18 times from June to December. The highest charging power of an average day grew 1.85 times (4.5 to 8.3 GW), the hours at that power 1.18 times (6.8 to 8.0). So about four fifths of the growth is power. That is power used, not installed capacity.
- **Share of all energy.** Charging was 0.5% of demand met in June and 1.4% in December.
- **The published discharge is not all storage.** Storage cannot give back more than it takes, yet published discharge was 111% of charging in both August and September, and higher than charging on 71% and 90% of days. At 85% efficiency, about 9 GWh a day in those months must have come from elsewhere. The likely source is river water: some pumped storage plants also run as ordinary hydro in the monsoon. We have not confirmed that. Discharge figures are therefore an upper limit, ours and those of others who use this column.
- **What it does for the evening.** The climb of demand minus wind and solar, from the midday low to the evening high, is 7 GW (9%) smaller with storage in June and 16 GW (18%) smaller in December.
- **Forecasting.** No gain yet from predicting the peak without storage: repeating the peak of 2 days before misses by 3.16% against 3.18% (interval of the difference -0.16 to +0.10). The live forecast's errors are not related to changes in charging either (slope 0.38, interval -0.43 to 1.14, 151 days).

## Source of the definition

The TimeSeries sheet of the daily report says, under the table, that demand met "includes storage load comprising pumping and BESS charging". Wording about storage first shows up in our copies in early May 2026, when the storage column was added; reports up to at least late August 2025 do not mention it. The peak here comes from the 15-minute table and matches the official daily peak (median ratio 0.9989).

## Tried and dropped (2026-12-24)

- **Storage switching as a cause of frequency swings.** Frequency falls 12.5 mHz for each GW that storage adds in 15 minutes, but that is time of day: within the same month and slot it is 2.1 mHz (interval -5.8 to 1.6).
- **Forecasting demand and charging separately.** Every 15 minutes, two days ahead, 50 days of learning, refitted weekly: 2.73% both ways (interval of the difference -0.011 to +0.015).
- **Do steeper mornings bring more night charging?** Across the year they rise together, but from October to December a plain upward trend explains it better, so no claim.

## Limits

- Evening figures use published discharge, which seems to include river water in August to October, so they overstate what storage did in those months.

- Less than one year of data. Season and new capacity cannot be told apart, and December's smaller effect at the peak shows this is not a steady climb.
- Pumped hydro charged before June 2026 too, but the amount was not published. So growth in demand against last year cannot be corrected, and the 4.5 GW is a level, not the growth caused by storage.
- "Coal made 85% of power while it charged" describes the mix at that moment. It does not say which plant was turned up to serve the charging.
- Lower climb means arithmetic with storage taken out, not a model of what the grid would have done without it.

## Is it new?

The closest work we found is EAC-PM Working Paper 53 (July 2026), "The Duck and The Camel" ([PDF](https://eacpm.gov.in/wp-content/uploads/2026/07/2026.07.03_Working_Paper_Current.pdf)). It uses the same 15-minute data. Its storage section (pages 25 to 28) measures India's discharge only, on 22 days (10 to 31 May 2026, 23.8 GWh a day), before charging was published, and shows charging with California's data. It treats demand met as electricity consumed (page 6), and describes winter's two humps (page 13) without linking them to storage. Read in full on 2026-12-24. Its figures check out against our data: the same May 2026 ramps (-52.57 and +73.67 GW, page 11) and the same 23.8 GWh. It never says that demand met includes charging, and it sizes the storage needed to halve the May evening climb at 130 GWh (page 32).

Three web searches (2026-12-23) found nothing that takes charging out of India's peak or shows the move to two cycles a day. Write "we found no", not "first".
