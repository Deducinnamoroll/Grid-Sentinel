# Notes: ML/Study2/hour_boundary.py

**Runs:** by hand, about 5 seconds; nothing in the daily workflow uses it
**Reads:** `Dataset/study2_scada.csv`, `Dataset/study1_daily.csv`
**Tests:** `tests/test_hour_boundary.py`
**Added:** 2026-12-23

---

## In plain English

India's grid frequency jumps up on the hour, at every hour of the day, and falls back within 15 minutes. The jump averages 38 mHz and its daily average was above zero on all 761 days measured (2024-11-04 to 2026-12-22). Nearly half of all high readings (above 50.2 Hz) are the ones taken exactly on the hour.

## Results

| | |
|---|---|
| Mean jump against the readings 15 minutes either side | 37.6 mHz |
| Largest and smallest | 09:00, 71 mHz; 15:00, 15 mHz |
| Hours with a 95% interval above zero | 24 of 24 |
| Quarterly mean | 27 to 48 mHz, no fading |
| Change from :45 to :00, demand rising / falling | +37 / +35 mHz |
| Readings above 50.2 Hz, on the hour against the rest | 2.6 times as often (2.2 to 3.2) |
| Readings below 49.7 Hz, on the hour against the rest | 0.57 times as often (0.42 to 0.71) |
| Next-day error: always 50 Hz / 28-day mean without the quarter-hour shape / with it | 71.1 / 68.0 / 64.7 mHz |

## What is known and what is not

- **Known for India:** a Forum of Regulators sub-group report (February 2018) says short, sharp excursions occur at hour boundaries. It also says hourly bids cause steep ramps there, and that 15-minute bidding on the exchanges (since April 2012) reduced frequency fluctuations.
- **Known for Europe:** the jump comes from generation changing in trading blocks while load changes smoothly. It typically points up in the morning and down in the evening (Kruse et al. 2021, arXiv 2106.09538). It shrank when day-ahead trading moved from hourly to 15-minute blocks in October 2025 (Boettcher et al. 2026, arXiv 2602.09645).
- **Not found in our searches:** its size in India hour by hour, that it persists in 2024 to 2026 under 15-minute blocks, and that it points up at all 24 hours whichever way demand is moving. Write "we found no", not "first".

## Cautions

- **The cause is not known.** Load switching off on the hour was tested and is not supported: from day to day, the demand step and the frequency step at the same clock time are almost unrelated (correlation 0.03).
- One reading every 15 minutes. The source does not say whether a reading is an instant or an average, and the peak within the hour change cannot be seen. European studies use readings every second, so sizes cannot be compared directly; directions can, with care.
- The jump is not a reason for more low-frequency events: those are rarer on the hour.

## Low evenings and shortage

Share of evenings (16:30 to 20:00) with a reading below 49.7 Hz, by that day's reported shortage outside solar hours: 2% with none, 69% above 3,000 MW. Without September and October 2026, the worst months, it is still 2% against 45% (20 evenings). This is a same-day association. Shortage may lower frequency, or both may follow from the same tight supply.

## Tried and dropped (2026-12-23, one-off scripts)

- **Two-day warning of low frequency from the demand forecast.** Adds nothing over recent frequency (PR-AUC 0.411 against 0.412; 95% interval of the difference -0.028 to 0.020).
- **Yesterday's shortage as a warning.** No clear gain (0.334 against 0.328; -0.007 to 0.019).
- **Demand above our forecast.** Real but small: one standard deviation adds 0.35 points to the share of the day below 49.9 Hz (mean 6.6), p 0.005; 0.25 points and p 0.03 without September and October 2026.
- **Size of Grid-India's forecast error.** No useful relation to frequency that day.
- **Steeper sunset ramps.** Low readings cluster around sunset, but steeper evening ramps did not mean more of them.

Several ideas were tried on the same data, so a finding with a p-value near 0.03 should not be leaned on. The hourly jump does not depend on this.
