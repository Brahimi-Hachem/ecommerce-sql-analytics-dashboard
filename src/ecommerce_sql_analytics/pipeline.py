"""End-to-end run: download, clean, build the star schema, check, export, answer the questions.

Run: python -m ecommerce_sql_analytics.pipeline
"""

from __future__ import annotations

from ecommerce_sql_analytics.clean import build_sales, read_sheets, write_report
from ecommerce_sql_analytics.download import RAW_DIR, download
from ecommerce_sql_analytics.queries import OUTPUT_DIR, run_queries
from ecommerce_sql_analytics.warehouse import (
    DEFAULT_DB,
    build_warehouse,
    export_tables,
    row_counts,
    run_checks,
)


def main() -> None:
    workbook = download(RAW_DIR)

    print("Cleaning ...")
    result = build_sales(read_sheets(workbook))
    report_path = write_report(result.report, OUTPUT_DIR)
    print(f"Data-quality report: {report_path}")

    print("Building star schema in DuckDB ...")
    build_warehouse(result, DEFAULT_DB)
    orphans, recon = run_checks(DEFAULT_DB)
    if int(orphans["orphan_rows"].sum()) != 0:
        raise SystemExit(f"Orphan foreign keys found:\n{orphans}")
    row = recon.iloc[0]
    if abs(row["source_revenue"] - row["fact_revenue"] - row["excluded_revenue"]) > 0.01:
        raise SystemExit(f"Revenue does not reconcile:\n{recon}")
    if row["source_rows"] != row["fact_rows"] + row["excluded_rows"]:
        raise SystemExit(f"Row counts do not reconcile:\n{recon}")
    print(f"Row counts: {row_counts(DEFAULT_DB)}")
    print("Checks passed: no orphan keys, revenue and rows reconcile to source.")

    files = export_tables(DEFAULT_DB)
    print(f"Exported {len(files)} files to data/exports/ (CSV and Parquet).")

    counts = run_queries(DEFAULT_DB, OUTPUT_DIR)
    for name, n in counts.items():
        print(f"  outputs/{name}.csv: {n:,} rows")


if __name__ == "__main__":
    main()
