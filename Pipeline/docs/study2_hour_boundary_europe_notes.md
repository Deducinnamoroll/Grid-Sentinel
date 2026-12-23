# Notes: ML/Study2/hour_boundary_europe.py and fetch_europe_frequency.py

**Runs:** by hand; the comparison takes a few seconds, the download about 90 minutes (the API allows 2 requests a minute and was often busy). Nothing in the daily workflow uses either
**Reads:** `ML/Study2/europe_frequency_15min.csv`, `Dataset/study2_scada.csv`
**Tests:** `tests/test_europe_frequency.py`
**Data:** Energy-Charts, Fraunhofer ISE, 1-second frequency from Freiburg, [energy-charts.info](https://www.energy-charts.info), CC BY 4.0. One day in 8, 98 days; only four values per quarter-hour are kept
**Added:** 2026-12-23

---

## In plain English

India's hourly frequency jump is not the same thing as Europe's. Measured the same way on the same days, Europe's frequency jumps up at some hours and down at others, and the jump halved after Europe moved to 15-minute trading in October 2025. India's never points clearly down at any hour, and was nearly six times the size of Europe's after that change.

## Verdicts, by rules written before any European result was seen

| Rule | Result |
|---|---|
| **Method check:** Europe's jump must shrink after the reform | **Pass.** 15.0 to 7.5 mHz, change -7.4 (95% -9.6 to -5.2). All four versions pass |
| **Direction:** before the reform, Europe has 3 or more clearly down hours on both measures, India none | **Holds** on the main version: Europe 5 and 7, India 0 and 0. Three of four versions hold, **one is unclear** |
| **Persistence:** India's jump against Europe's after the reform | India larger by 36.5 mHz (32.4 to 39.7). All four versions agree |

| European reading | Down hours before the reform (jump, :45 to :00) | Verdict on direction | India minus Europe after the reform |
|---|---|---|---|
| Instant (main) | 5, 7 | Holds | +36.5 mHz |
| 1-minute mean | 10, 10 | Holds | +36.2 |
| Mean of the 15 minutes that follow | 14, 14 | Holds | +36.4 |
| Mean of the 15 minutes before | 4, 0 | Unclear | +38.9 |

India on the same days: up at 22 of 24 hours before the reform (40 days) and 24 of 24 after (56 days), never clearly down.

## What it means

Europe's jumps are usually explained by generation changing in hourly trading blocks, and they shrink when trading blocks shrink. India has traded in 15-minute blocks since 2012, yet its jump is larger and one-sided. So the European explanation alone does not account for India's. That fits the operator's own account, loads switched together on the hour, but does not prove it (see `study2_hour_boundary_notes.md`).

## Limits

- The Indian report calls its readings instantaneous (the sheet's title), which is the main version. The one unclear case applies only if they were really averages of the 15 minutes before.
- Whole UTC days were downloaded, so Europe has no jump at 00:00 and 01:00 German time. The first run compared India's 24 hours with Europe's 22 in the persistence test; it now uses the same 22. The rules and all verdicts stayed the same (+35.8 before, +36.5 after).
- 40 days before the reform and 56 after, and the reform is not the only thing that changed.
- The two grids differ in size, inertia and control, so the size of a jump says little about how well either is run.
