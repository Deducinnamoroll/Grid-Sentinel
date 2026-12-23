# Notes: tests/

**Files:** `tests/test_parsers.py`, `tests/test_dashboard_insights.py`, `tests/conftest.py`, workflow `.github/workflows/tests.yml`
**Purpose:** Catch a parser that changes behaviour before its output reaches the datasets.

---

## In plain English

Each parser is run on one real NLDC report from every era in which the report layout changed, and what it produces is compared with what the committed datasets already hold for that day. Those datasets were checked against the raw reports, so a difference means a code change broke a parser on that layout.

## What is tested

| Test | Reports | Compares with |
|---|---|---|
| `test_study1_parser_matches_dataset` | all 10 | the day's row in `study1_daily.csv`, every parsed column |
| `test_states_parser_matches_dataset` | all 10 | the day's entities and values in `study3_states.csv`, and that every entity has a region |
| `test_scada_parser_matches_dataset` | the 5 with a TimeSeries sheet | the day's 96 slots in `study2_scada.csv`, after `study2_io.slim` |
| `test_append_study1_restores_day_exactly` / `..._study3_...` | 29.09.26 | removes that day from a copy, re-appends it with `update_live.py`, requires the copy to be byte-identical |
| `test_append_study2_restores_day_exactly` | 19.11.26 | the same for `study2_scada.csv`; added 2026-11-20 with the storage columns, since the append aligns new rows to the stored header |
| `tests/test_dashboard_insights.py` (8 tests) | none, a small made-up daily frame | records, rank and record steps; each rule of the latest-day summary (all-time record, month record, "highest since", shortage wording); the stress calendar's demand share and gaps. Added 2026-12-22; the month-record test found that every first-year day would have been called a month record |
| `tests/test_cea_monthly.py` (4 tests) | none, the all-India lines of two real CEA monthly coal statements | both layouts (15 numbers in 2023, 10 from 2024) against each PDF's own totals; that receipt sources must add up; that an unknown layout is reported, not guessed. Added 2026-12-23 |
| `tests/test_shape_audit.py` (6 tests) | none, made-up frequency and the real daily file | the violation model's hour-shape inputs and the ridge half of the demand forecast do not change when later data does; the weekday correction counts only its own version; a missing day falls back to the LightGBM. Added 2026-12-23 |
| `tests/test_heat_response.py` (1 test) | none, made-up days | a planted temperature effect is recovered and a shock week is dropped. Added 2026-12-23 |
| `tests/test_coal_morning.py` (3 tests) | none, made-up days | climbs leave charging out of need, the gap is what the usual share does not explain, and the limits of the 2027 predictions. Added 2026-12-24 |
| `tests/test_who_covers.py` (4 tests) | none, made-up days | known shares are recovered, changes between months are ignored, days with few readings are dropped, a change planted only between weeks is found only there, and a planted reply to low frequency is recovered. Added 2026-12-24 |
| `tests/test_coal_return.py` (3 tests) | none, made-up days | coal's response splits exactly into returning units and harder use, and returning units show only in the weekly part; weeks after low standby are told apart from other weeks. Added 2026-12-24 |
| `tests/test_outage_reasons.py` (2 tests) | none, a made-up report sheet | units are sorted by reason, a unit split over a page break counts once, and a day that does not add up to the report's total is refused. Added 2026-12-24 |
| `tests/test_rule_change_2022.py` (3 tests) | none, made-up days | the break is found and ranked first, two planted steps are found and beat a gradual recovery, state changes are in percent, and small states are left out. Added 2026-12-24 |
| `tests/test_storage_timing.py` (2 tests) | none, made-up evenings | the best schedule levels the peak within its energy and power, and the plan never uses the day before. Added 2026-12-24 |
| `tests/test_past_night_charging.py` (1 test) | none, made-up nights | 2 GW of night charging added after the training year is recovered by all three versions. Added 2026-12-24 |
| `tests/test_storage_demand.py` (2 tests) | none, made-up days | the peak without storage charging, and its time, are found; short days are dropped. Added 2026-12-23 |
| `tests/test_europe_frequency.py` (3 tests) | none, made-up seconds | the four values kept per quarter-hour, gaps and faults left missing, and every weekday sampled equally. Added 2026-12-23 |
| `tests/test_hour_boundary.py` (3 tests) | none, made-up frequency | the hourly jump measure recovers a planted jump and skips gaps. Added 2026-12-23 |

Reports: 01.01.19, 15.06.20, 15.06.21, 15.06.22 (PDF, including run-together text), 01.06.23 (first XLS layout), 16.01.25, 13.02.26 (max OD as "OD/ UD"), 05.08.26 (relabelled shortage row), 29.09.26 (MOP_E1 sheet, blank rows in section C), 09.11.26 (current). The three 2026 layout changes are the ones that broke parsers silently; see `parse_psp_pdf_xls_notes.md` and `parse_psp_states_notes.md`.

The append tests guard the 2026-11-09 failure (a date stored with the wrong type crashed the new sort and the day was lost). Written on 2026-11-12, they also found that `append_study1` and `append_study3` read the CSV with pandas' default float parser and rewrote about 21 untouched lines with a different last digit on every append; both now read with `float_precision="round_trip"`, as `append_study2` already did.

## Running

```
python -m pytest tests -q
```
About 20 seconds locally. CI runs it on every push to `main` that touches `Scrapings/`, `Pipeline/study2_io.py`, `Pipeline/dashboard_insights.py` or `tests/` (the repo is public, so Actions minutes are free).

## When a test fails

- **After a parser change you meant to make:** re-parse the affected days into the datasets in the same commit (the 2026-11-10 repairs are examples), then the test passes again.
- **Otherwise:** the change broke that era's layout; the assertion names the report and the first differing columns or entities.
