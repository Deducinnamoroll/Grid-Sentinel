"""ML/Study2/fetch_outage_reasons.py on a made-up report sheet."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ML" / "Study2"))
import fetch_outage_reasons as f  # noqa: E402

HEAD = [
    "State/System",
    "Power Station",
    "Unit No.",
    "Planned Maintenance (MW)",
    "Forced Maintenance (Major) (MW)",
    "Forced Maintenance (Minor) (MW)",
    "Others Maintenance (MW)",
    "Date& Time of Maintenance",
    "Expected/sync",
    "Reasons/Present Status",
]


def sheet(total):
    n = np.nan
    return pd.DataFrame(
        [
            HEAD,
            list("1234567") + ["8", "9", "10"],
            ["Northern"] + [n] * 9,
            ["Haryana", "A", 1, 0, 0, 250, 0, "01/09/2026 10:00", n, "RSD/LOW SCHEDULE"],
            ["Haryana", "A", 2, 0, 600, 0, 0, "02/09/2026 10:00", n, "RESERVE SHUT DOWN /"],
            ["Haryana", "A", 2, 0, 600, 0, 0, "02/09/2026 10:00", n, "STANDBY UNIT"],  # the same unit over a page break
            ["Punjab", "B", 1, 0, 0, 210, 0, "03/09/2026 10:00", n, "CONSERVATION OF MAIN FUEL/RSD"],
            ["Punjab", "B", 2, 0, 0, 200, 0, "03/09/2026 10:00", n, "COAL SHORTAGE"],
            ["Punjab", "C", 1, 500, 0, 0, 0, "03/09/2026 10:00", n, "ANNUAL MAINTENANCE"],
            ["Punjab", "C", 2, 0, 0, 660, 0, "03/09/2026 10:00", n, "COAL FEEDING PROBLEM IN PLANT"],
            ["Gujarat", "SALAYA TPP", 1, 0, 0, 600, 0, "03/09/2026 10:00", n, "RSD/LOW SCHEDULE"],
            ["Gujarat", "MUNDRA UMTPP", 1, 0, 0, 800, 0, "03/09/2026 10:00", n, "F.D. FANS PROBLEM"],
            ["Punjab", "D", 1, 125, 0, 0, 0, "11/07/2014 08:20", n, "UNIT LIKELY TO BE SCRAPPED."],
            ["Total Northern", n, n, 625, 600, 2720, 0, n, n, n],
            ["Total", n, n, 625, 600, total - 1225, 0, n, n, n],
        ]
    )


def test_units_are_sorted_by_reason_and_counted_once():
    r = f.summary(sheet(3945), "2026-09-05")
    assert (r["spare"], r["saving_coal"], r["no_coal"], r["planned"], r["broken"], r["long_out"]) == (
        1.45,
        0.21,
        0.2,
        0.5,
        1.46,
        0.125,
    )
    assert (r["mundra"], r["spare_imported"]) == (0.8, 0.6)


def test_a_day_that_does_not_add_up_is_refused():
    with pytest.raises(ValueError):
        f.summary(sheet(5500), "2026-09-05")
