"""Monthly coal statement parser (Scrapings/fetch_cea.py), both layouts.

The all-India lines are copied from the real statements for May 2023 (15
numbers) and October 2026 (10 numbers); expected values checked against each
PDF's own million-tonne summary (receipt 72.1 and 81.4 Mt, consumption 71.5
and 82.4 Mt)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Scrapings"))
from fetch_cea import parse_monthly_coal  # noqa: E402

LINE_2023 = (
    "Total ALL INDIA 205945.50 51409.24 35891.95 49232.16 5426.16 9002.37 3351.98 4657.42 "
    "482.18 72152.27 140.35 66248.60 5258.06 71506.66 36619.93"
)
LINE_2026 = "Total ALL INDIA 225067.51 54018.33 4899.62 14609.71 1360.83 4538.67 1981.83 81408.98 82378.41 20329.01"


def test_2023_layout():
    r = parse_monthly_coal("header\n" + LINE_2023 + "\nNOTE", pd.Period("2023-05", "M"))
    assert (r["receipt_kt"], r["import_kt"], r["consumption_kt"], r["closing_stock_kt"]) == (
        72152.27,
        4657.42,
        71506.66,
        36619.93,
    )
    assert r["days_of_stock"] == pytest.approx(36619.93 / (71506.66 / 31), abs=0.01)


def test_2026_layout():
    r = parse_monthly_coal(LINE_2026, pd.Period("2026-10", "M"))
    assert (r["receipt_kt"], r["import_kt"], r["consumption_kt"], r["closing_stock_kt"]) == (
        81408.98,
        4538.67,
        82378.41,
        20329.01,
    )
    assert r["days_of_stock"] == 7.65


def test_sources_must_add_up():
    bad = LINE_2026.replace("54018.33", "50018.33")
    with pytest.raises(ValueError, match="do not add up"):
        parse_monthly_coal(bad, pd.Period("2026-10", "M"))


def test_unknown_layout_is_reported():
    with pytest.raises(ValueError, match="unexpected layout"):
        parse_monthly_coal("Total ALL INDIA 1.0 2.0 3.0", pd.Period("2026-10", "M"))
