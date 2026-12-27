"""One entry per dataset column: what it means, its unit and where it comes from."""

from data_dict_common import (
    DATE_FULL,
    DATE_GODDA,
    DATE_HOURLY,
    DATE_IR_XB,
    DATE_SCADA,
    DATE_SOLAR_HR,
    DATE_STATES,
    IR_CORRIDORS,
    REGIONS,
    SEC_A,
    SEC_B,
    SEC_ID,
    SEC_IR,
    SEC_KAGGLE,
    SEC_SCADA,
    SEC_STATES,
    SEC_XB,
    XB_COUNTRIES,
)

# ── Master knowledge table ────────────────────────────────────────────────────
# Each entry: column_name -> (unit, source_section, schema_start_date, notes)
# Entries not listed here get placeholders filled in by _infer().

KNOWN: dict[str, tuple[str, str, str, str]] = {}


def _add(col: str, unit: str, section: str, start: str, notes: str = "") -> None:
    KNOWN[col] = (unit, section, start, notes)


# Identifiers
_add(
    "date",
    "date (YYYY-MM-DD)",
    SEC_ID,
    DATE_FULL,
    "PSP report date. For XLS files this is the 'Date of Reporting' minus one day. "
    "For PDF files this is extracted from the subject line.",
)
_add(
    "datetime",
    "datetime",
    SEC_ID,
    DATE_HOURLY,
    "Full datetime string from the Kaggle hourly load file (study1_hourly only).",
)
_add(
    "time", "HH:MM", SEC_ID, DATE_SCADA, "Time label for the 15-minute slot (study2_scada only). String, e.g. '00:00'."
)
_add(
    "hhmm",
    "integer (HHMM)",
    SEC_ID,
    DATE_SCADA,
    "Numeric time identifier for the slot: 0 = 00:00, 100 = 01:00, 1545 = 15:45 "
    "(study2_scada only). Useful for sorting and grouping.",
)

# Evening peak demand by region
for r, rname in REGIONS.items():
    _add(f"evening_peak_demand_{r}_mw", "MW", SEC_A, DATE_FULL, f"Evening peak demand met in {rname}.")

# Peak shortage by region
for r, rname in REGIONS.items():
    _add(
        f"peak_shortage_{r}_mw", "MW", SEC_A, DATE_FULL, f"Peak demand shortage in {rname}. Zero indicates no shortage."
    )

# Energy met by region
for r, rname in REGIONS.items():
    _add(f"energy_met_{r}_mu", "MU", SEC_A, DATE_FULL, f"Energy met (consumed) in {rname} over the reporting day.")

# Regional generation by source
for r, rname in REGIONS.items():
    _add(f"hydro_gen_{r}_mu", "MU", SEC_A, DATE_FULL, f"Hydro generation in {rname}.")
    _add(f"wind_gen_{r}_mu", "MU", SEC_A, DATE_FULL, f"Wind generation in {rname}.")
    _add(f"solar_gen_{r}_mu", "MU", SEC_A, DATE_FULL, f"Solar generation in {rname}.")

# Energy shortage by region
for r, rname in REGIONS.items():
    _add(
        f"energy_shortage_{r}_mu",
        "MU",
        SEC_A,
        DATE_FULL,
        f"Energy shortage in {rname}. Positive values indicate unmet demand.",
    )

# Max demand met by region
for r, rname in REGIONS.items():
    _add(f"max_demand_met_{r}_mw", "MW", SEC_A, DATE_FULL, f"Maximum demand met in {rname} during the day.")

# Time of max demand met (study2_scada only)
for r, rname in REGIONS.items():
    _add(
        f"time_max_demand_met_{r}",
        "HH:MM",
        SEC_SCADA,
        DATE_SCADA,
        f"Time at which maximum demand was met in {rname} (study2_scada only).",
    )

# Frequency statistics
_add(
    "freq_fvi",
    "index",
    SEC_B,
    DATE_FULL,
    "Frequency Variation Index as printed by NLDC: a small dimensionless index of "
    "how far frequency strayed from 50 Hz over the day (0 = held at 50 Hz). Not a "
    "percentage; real days 2018-2026 range 0.01 to 0.43. Values outside [0, 5] are "
    "source typos and are nulled by the parser (2021-03-02 printed 49.215, a Hz value).",
)
_add("freq_pct_below_497", "%", SEC_B, DATE_FULL, "Percentage of the day with frequency below 49.7 Hz.")
_add("freq_pct_497_498", "%", SEC_B, DATE_FULL, "Percentage of the day with frequency in the range [49.7, 49.8) Hz.")
_add("freq_pct_498_499", "%", SEC_B, DATE_FULL, "Percentage of the day with frequency in the range [49.8, 49.9) Hz.")
_add("freq_pct_below_499", "%", SEC_B, DATE_FULL, "Cumulative percentage of the day with frequency below 49.9 Hz.")
_add(
    "freq_pct_499_5005",
    "%",
    SEC_B,
    DATE_FULL,
    "Percentage of the day with frequency in the normal band [49.9, 50.05] Hz.",
)
_add("freq_pct_above_5005", "%", SEC_B, DATE_FULL, "Percentage of the day with frequency above 50.05 Hz.")

# Instantaneous frequency (study2_scada only)
_add(
    "freq_hz",
    "Hz",
    SEC_SCADA,
    DATE_SCADA,
    "System frequency for the 15-minute slot (study2_scada only). NLDC nominal band: 49.7 to 50.2 Hz.",
)

# National generation mix
_add("gen_coal_mu", "MU", SEC_B, DATE_FULL, "National coal thermal generation.")
_add("gen_lignite_mu", "MU", SEC_B, DATE_FULL, "National lignite thermal generation.")
_add("gen_hydro_mu", "MU", SEC_B, DATE_FULL, "National hydro generation.")
_add("gen_nuclear_mu", "MU", SEC_B, DATE_FULL, "National nuclear generation.")
_add("gen_gas_mu", "MU", SEC_B, DATE_FULL, "National gas-based generation.")
_add(
    "gen_res_mu",
    "MU",
    SEC_B,
    DATE_FULL,
    "National renewable energy source (RES) generation. Includes wind, solar, "
    "small hydro, biomass and other non-conventional sources.",
)
_add("gen_total_mu", "MU", SEC_B, DATE_FULL, "Total national generation.")

# Share indicators
_add(
    "share_res_pct",
    "%",
    SEC_B,
    DATE_FULL,
    "Renewable energy share as a percentage of total generation "
    "(gen_res_mu / gen_total_mu * 100). Taken from the report's share row, but "
    "recomputed from the gen columns when the printed value is off by more than "
    "1 point (stale share rows in some NLDC files, e.g. 2024-03-12 printed 96.8%).",
)
_add(
    "share_nonfossil_pct",
    "%",
    SEC_B,
    DATE_FULL,
    "Non-fossil fuel share (nuclear + hydro + RES) as a percentage of total generation "
    "((gen_hydro_mu + gen_nuclear_mu + gen_res_mu) / gen_total_mu * 100). Recomputed "
    "from the gen columns when the printed value is off by more than 1 point.",
)

# Outages by sector and region
for r, rname in REGIONS.items():
    _add(f"outage_central_{r}_mw", "MW", SEC_B, DATE_FULL, f"Central sector forced outages in {rname}.")
    _add(f"outage_state_{r}_mw", "MW", SEC_B, DATE_FULL, f"State sector forced outages in {rname}.")
    _add(f"outage_total_{r}_mw", "MW", SEC_B, DATE_FULL, f"Total forced outages (central + state) in {rname}.")

# Inter-regional exchange
for r, rname in REGIONS.items():
    _add(f"ie_schedule_{r}_mu", "MU", SEC_B, DATE_FULL, f"Scheduled inter-regional energy exchange for {rname}.")
    _add(f"ie_actual_{r}_mu", "MU", SEC_B, DATE_FULL, f"Actual inter-regional energy exchange for {rname}.")
    _add(
        f"ie_odud_{r}_mu",
        "MU",
        SEC_B,
        DATE_FULL,
        f"Over-drawal or under-drawal from the inter-regional exchange schedule for {rname}. Positive = over-drawal.",
    )

# Traditional transnational (legacy columns, pre-XB restructure)
_add(
    "trans_bhutan_mu",
    "MU",
    SEC_B,
    DATE_FULL,
    "Legacy transnational exchange with Bhutan. Superseded by xb_* columns from ~FY2023-24.",
)
_add(
    "trans_nepal_mu",
    "MU",
    SEC_B,
    DATE_FULL,
    "Legacy transnational exchange with Nepal. Superseded by xb_* columns from ~FY2023-24.",
)
_add(
    "trans_bangladesh_mu",
    "MU",
    SEC_B,
    DATE_FULL,
    "Legacy transnational exchange with Bangladesh. Superseded by xb_* columns from ~FY2023-24.",
)
_add(
    "trans_godda_bangladesh_mu",
    "MU",
    SEC_XB,
    DATE_GODDA,
    "Energy exported from the Adani Godda ultra-supercritical plant to Bangladesh. "
    "Appears as a separate line in the cross-border section from approximately FY2023-24.",
)

# Diversity factors
_add(
    "diversity_regional",
    "ratio",
    SEC_B,
    DATE_FULL,
    "All-India regional demand diversity factor. Ratio of the sum of regional peaks "
    "to the actual all-India peak. A value below 1 indicates that regional peaks "
    "do not coincide.",
)
_add(
    "diversity_state",
    "ratio",
    SEC_B,
    DATE_FULL,
    "All-India state demand diversity factor. Similar to diversity_regional but computed at the state level.",
)

# IR-Line corridor flows
for prefix, (a, b) in IR_CORRIDORS.items():
    _add(
        f"{prefix}_import_mu",
        "MU",
        SEC_IR,
        DATE_IR_XB,
        f"Energy {a} imported from {b} over the {a}-{b} inter-regional lines "
        f"(sum of all {a}-{b} lines, as seen from {a}'s side).",
    )
    _add(
        f"{prefix}_export_mu",
        "MU",
        SEC_IR,
        DATE_IR_XB,
        f"Energy {a} exported to {b} over the {a}-{b} inter-regional lines "
        f"(sum of all {a}-{b} lines, as seen from {a}'s side).",
    )
    _add(
        f"{prefix}_net_mu",
        "MU",
        SEC_IR,
        DATE_IR_XB,
        f"Net {a}-{b} exchange from {a}'s side: import minus export. "
        f"Positive = {a} is a net importer from {b}; negative = net flow {a} to {b}.",
    )

# Solar / nonsolar peak-hour statistics
_add(
    "solar_hr_peak_mw",
    "MW",
    SEC_A,
    DATE_SOLAR_HR,
    "Peak solar generation recorded during the solar peak hour of the day.",
)
_add("solar_hr_shortage_mw", "MW", SEC_A, DATE_SOLAR_HR, "Demand shortage during the solar peak hour.")
_add(
    "nonsolar_hr_peak_mw",
    "MW",
    SEC_A,
    DATE_SOLAR_HR,
    "Peak demand in non-solar hours (i.e., excluding the solar peak window).",
)
_add("nonsolar_hr_shortage_mw", "MW", SEC_A, DATE_SOLAR_HR, "Demand shortage during non-solar hours.")

# Cross-border exchange (restructured XB columns, ~FY2023-24 onward)
for key, cname in XB_COUNTRIES.items():
    _add(f"xb_export_{key}_mu", "MU", SEC_XB, DATE_IR_XB, f"Energy exported from India to {cname}.")
    _add(f"xb_import_{key}_mu", "MU", SEC_XB, DATE_IR_XB, f"Energy imported by India from {cname}.")
    _add(
        f"xb_net_{key}_mu",
        "MU",
        SEC_XB,
        DATE_IR_XB,
        f"Net exchange with {cname} from India's perspective (import minus export). Positive = net import by India.",
    )

# SCADA real-time generation (study2_scada slot-level columns)
_add("demand_met_mw", "MW", SEC_SCADA, DATE_SCADA, "National demand met in the 15-minute slot.")
_add("nuclear_mw", "MW", SEC_SCADA, DATE_SCADA, "Nuclear generation in the slot.")
_add("wind_mw", "MW", SEC_SCADA, DATE_SCADA, "Wind generation in the slot.")
_add("solar_mw", "MW", SEC_SCADA, DATE_SCADA, "Solar generation in the slot.")
_add("hydro_mw", "MW", SEC_SCADA, DATE_SCADA, "Hydro generation in the slot.")
_add("gas_mw", "MW", SEC_SCADA, DATE_SCADA, "Gas-based generation in the slot.")
_add("thermal_mw", "MW", SEC_SCADA, DATE_SCADA, "Thermal (coal + lignite) generation in the slot.")
_add("others_mw", "MW", SEC_SCADA, DATE_SCADA, "Other generation sources in the slot (small hydro, biomass, etc.).")
_add("net_demand_met_mw", "MW", SEC_SCADA, DATE_SCADA, "Net demand met after subtracting embedded renewables.")
_add(
    "total_gen_mw",
    "MW",
    SEC_SCADA,
    DATE_SCADA,
    "Total generation in the slot: the seven source columns plus storage_gen_mw "
    "(equal to within 2 MW in every slot since 2026-06-01).",
)
_add("net_trans_exchange_mw", "MW", SEC_SCADA, DATE_SCADA, "Net transmission exchange in the slot.")
_add(
    "storage_demand_mw",
    "MW",
    SEC_SCADA,
    "2026-06-01",
    "Storage load in the slot: pumped hydro pumping and battery (BESS) charging. "
    "Included in demand_met_mw. Empty before NLDC added it to the report.",
)
_add(
    "storage_gen_mw",
    "MW",
    SEC_SCADA,
    "2026-05-06",
    "Generation from storage in the slot: pumped hydro and battery (BESS) discharge. "
    "Included in total_gen_mw, and not in hydro_mw (hydro excludes pumped hydro). "
    "NLDC reports it from 2026-05-06; empty before.",
)

# Kaggle hourly load columns (study1_hourly only)
_add(
    "National Hourly Demand",
    "MW",
    SEC_KAGGLE,
    DATE_HOURLY,
    "National hourly demand from the Kaggle India Hourly Load dataset. Covers 2019-01-01 to 2024-04-30.",
)
_add(
    "Northern Region Hourly Demand",
    "MW",
    SEC_KAGGLE,
    DATE_HOURLY,
    "Northern Region hourly demand from the Kaggle dataset.",
)
_add(
    "Western Region Hourly Demand",
    "MW",
    SEC_KAGGLE,
    DATE_HOURLY,
    "Western Region hourly demand from the Kaggle dataset.",
)
_add(
    "Eastern Region Hourly Demand",
    "MW",
    SEC_KAGGLE,
    DATE_HOURLY,
    "Eastern Region hourly demand from the Kaggle dataset.",
)
_add(
    "Southern Region Hourly Demand",
    "MW",
    SEC_KAGGLE,
    DATE_HOURLY,
    "Southern Region hourly demand from the Kaggle dataset.",
)
_add(
    "North-Eastern Region Hourly Demand",
    "MW",
    SEC_KAGGLE,
    DATE_HOURLY,
    "North-Eastern Region hourly demand from the Kaggle dataset.",
)

# study3_states columns (long format -- one row per state/UT/entity per day)
_add(
    "region",
    "NR/WR/SR/ER/NER",
    SEC_STATES,
    DATE_STATES,
    "Region the state/UT/entity belongs to. Resolved from a static lookup table "
    "(Scrapings/parse_psp_states.py's STATE_TO_REGION), not read positionally from "
    "the source report -- the report's own region label is a merged cell that lands "
    "on an inconsistent row per group, so it can't be trusted directly.",
)
_add(
    "state",
    "name",
    SEC_STATES,
    DATE_STATES,
    "State, UT, or grid entity name (also includes distinct bulk-consumer/railway "
    "drawal entities NLDC reports alongside states, e.g. 'Railways_NR ISTS'). "
    "Normalized to one canonical name per entity across the full time range even "
    "where the underlying administrative name changed (e.g. J&K's Aug 2019 split "
    "into J&K + Ladakh UTs, Puducherry's older 'Pondy' abbreviation) -- see "
    "STATE_NAME_ALIASES for the exact mapping.",
)
_add("max_demand_met_mw", "MW", SEC_STATES, DATE_STATES, "Maximum demand met by this state/entity during the day.")
_add("shortage_max_demand_mw", "MW", SEC_STATES, DATE_STATES, "Shortage during the state/entity's maximum demand.")
_add(
    "energy_met_mu", "MU", SEC_STATES, DATE_STATES, "Energy met (consumed) by this state/entity over the reporting day."
)
_add("drawal_schedule_mu", "MU", SEC_STATES, DATE_STATES, "Scheduled power drawal for this state/entity.")
_add("od_ud_mu", "MU", SEC_STATES, DATE_STATES, "Overdrawal(+)/Underdrawal(-) relative to the scheduled drawal.")
_add(
    "max_od_mw",
    "MW",
    SEC_STATES,
    DATE_STATES,
    "Maximum overdrawal during the day. Reported up to 2026-11-17; from 2026-11-18 NLDC prints the "
    "maximum Area Control Error in this column instead (see max_ace_mw), so this is empty from that date. "
    "Where the report gives 'max OD/ max UD', the OD (first) figure.",
)
_add("energy_shortage_mu", "MU", SEC_STATES, DATE_STATES, "Energy shortage for this state/entity.")
_add(
    "max_ace_mw",
    "MW",
    SEC_STATES,
    "2026-11-18",
    "Maximum Area Control Error (ACE) during the day, the positive (+ve) figure of NLDC's '+ve/ -ve' pair. "
    "ACE is the deviation from scheduled interchange adjusted for frequency; NLDC reports it in place of "
    "maximum overdrawal from 2026-11-18. Empty before that date.",
)
