"""Star-schema tests on the synthetic workbook: row counts, orphan keys, reconciliation."""

import duckdb

from ecommerce_sql_analytics.clean import build_sales
from ecommerce_sql_analytics.warehouse import build_warehouse, run_checks


def _built(synthetic_sheets, tmp_path):
    result = build_sales(synthetic_sheets)
    db = build_warehouse(result, tmp_path / "test.duckdb")
    return result, db


def test_row_counts_match_cleaned_data(synthetic_sheets, tmp_path):
    result, db = _built(synthetic_sheets, tmp_path)
    con = duckdb.connect(str(db), read_only=True)
    fact_rows = con.execute("SELECT count(*) FROM fact_sales").fetchone()[0]
    products = con.execute("SELECT count(*) FROM dim_product").fetchone()[0]
    customers = con.execute("SELECT count(*) FROM dim_customer WHERE is_known").fetchone()[0]
    days = con.execute("SELECT count(*) FROM dim_date").fetchone()[0]
    con.close()
    assert fact_rows == len(result.sales) == result.report["kept_rows"]
    assert products == result.sales["stock_code"].nunique() == 3  # 85123A, 22423, 21730
    assert customers == result.sales["customer_id"].dropna().nunique() == 3
    assert days == 5  # 5 to 9 January 2010 inclusive


def test_no_orphan_foreign_keys(synthetic_sheets, tmp_path):
    _, db = _built(synthetic_sheets, tmp_path)
    orphans, _ = run_checks(db)
    assert orphans["orphan_rows"].tolist() == [0, 0, 0, 0]


def test_revenue_reconciles_with_source(synthetic_sheets, tmp_path):
    result, db = _built(synthetic_sheets, tmp_path)
    _, recon = run_checks(db)
    row = recon.iloc[0]
    assert abs(row["source_revenue"] - row["fact_revenue"] - row["excluded_revenue"]) < 0.01
    assert row["source_rows"] == row["fact_rows"] + row["excluded_rows"]
    assert abs(row["source_revenue"] - result.report["source_revenue"]) < 0.01
