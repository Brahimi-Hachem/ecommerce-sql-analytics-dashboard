"""Shared fixtures: a small synthetic workbook that mirrors the UCI Online Retail II layout."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from ecommerce_sql_analytics.clean import SHEET_NAMES

COLUMNS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price",
           "Customer ID", "Country"]


def _line(invoice, code, qty, when, price, customer, country="United Kingdom", desc=None):
    return [invoice, code, desc or f"ITEM {code}", qty, datetime.fromisoformat(when), price,
            customer, country]


@pytest.fixture()
def synthetic_sheets() -> dict[str, pd.DataFrame]:
    ok = _line("1001", "85123A", 2, "2010-01-05 10:00", 2.50, 100.0)
    ok_repeat = list(ok)  # a genuine repeated line inside sheet 1
    rows_sheet1 = [
        ok,
        ok_repeat,
        _line("1002", "22423", 3, "2010-01-06 11:00", 10.0, 101.0, "France"),
        _line("C1003", "22423", -1, "2010-01-07 12:00", 10.0, 101.0, "France"),
        _line("1004", "POST", 1, "2010-01-07 12:30", 18.0, 101.0, "France"),
        _line("1005", "84406B", 4, "2010-01-08 09:00", 0.0, 102.0),
        _line("1006", "47566", 20000, "2010-01-08 09:30", 1.0, 102.0),
        _line("1007", "21730", 1, "2010-01-08 10:00", 6.0, None, "Germany"),
    ]
    # Sheet 2 repeats the first line once (cross-sheet overlap) and adds one new line.
    rows_sheet2 = [
        ok,
        _line("1008", "21730", 5, "2010-01-09 08:00", 6.0, 103.0, "Germany"),
    ]
    return {
        SHEET_NAMES[0]: pd.DataFrame(rows_sheet1, columns=COLUMNS),
        SHEET_NAMES[1]: pd.DataFrame(rows_sheet2, columns=COLUMNS),
    }
