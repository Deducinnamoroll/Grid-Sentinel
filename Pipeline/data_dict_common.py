"""Paths, date ranges and section names used across the data dictionary."""

from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = REPO_ROOT / "Dataset"

STUDY1_D = DATASET_DIR / "study1_daily.csv"
STUDY1_H = DATASET_DIR / "study1_hourly.csv"
STUDY2 = DATASET_DIR / "study2_scada.csv"
STUDY3 = DATASET_DIR / "study3_states.csv"
OUT_XLSX = DATASET_DIR / "data_dictionary.xlsx"

# ── Region/country abbreviation maps (for generated descriptions) ─────────────
REGIONS = {
    "nr": "Northern Region",
    "wr": "Western Region",
    "sr": "Southern Region",
    "er": "Eastern Region",
    "ner": "North-Eastern Region",
    "total": "All-India total",
}

XB_COUNTRIES = {
    "bhutan": "Bhutan",
    "nepal": "Nepal",
    "bangladesh": "Bangladesh",
    "myanmar": "Myanmar",
}

# (first-named region, second region). NLDC's IR-Line sheet groups lines under
# "Import/Export of <A> (With <B>)" and reports import, export and net from A's
# side ("Import=(+ve) /Export =(-ve) for NET"), so a negative net means A sent
# energy to B. Verified 2026-11-08 against 13.03.24's IR-Line sheet and the data
# (ir_er_nr_net_mu is negative on 97% of days: ER exports to NR).
IR_CORRIDORS = {
    "ir_er_nr": ("ER", "NR"),
    "ir_er_wr": ("ER", "WR"),
    "ir_er_sr": ("ER", "SR"),
    "ir_er_ner": ("ER", "NER"),
    "ir_ner_nr": ("NER", "NR"),
    "ir_wr_nr": ("WR", "NR"),
    "ir_wr_sr": ("WR", "SR"),
}

# ── Schema start dates ────────────────────────────────────────────────────────
# These are approximate. Columns exist from the first PSP file that contains
# the relevant section. Earlier files leave these columns null.
DATE_FULL = "2018-12-31"  # first PSP in File2_Raw
DATE_IR_XB = "2023-04-01"  # IR-Line and restructured XB sections (~FY2023-24)
DATE_SOLAR_HR = "2023-04-01"  # solar/nonsolar peak-hour section
DATE_GODDA = "2023-04-01"  # Adani Godda plant export to Bangladesh
DATE_SCADA = "2024-11-04"  # first date in study2_scada
DATE_HOURLY = "2019-01-01"  # first date in Kaggle hourly load file
DATE_STATES = "2018-12-31"  # first date in study3_states

# ── Section labels from PSP report ────────────────────────────────────────────
SEC_A = "Section A (National Overview)"
SEC_B = "Section B (Inter-Regional)"
SEC_IR = "IR-Line table (Section B appendix)"
SEC_XB = "Cross-border table (Section B appendix)"
SEC_SCADA = "TimeSeries sheet (SCADA)"
SEC_KAGGLE = "Kaggle India Hourly Load dataset"
SEC_STATES = "Section C (Power Supply Position in States)"
SEC_ID = "Identifier"
