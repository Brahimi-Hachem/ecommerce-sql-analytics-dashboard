"""Build the DuckDB star schema from cleaned data, run integrity checks, export the tables."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from ecommerce_sql_analytics.clean import CleanResult

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / "sql"
DEFAULT_DB = ROOT / "data" / "warehouse.duckdb"
EXPORT_DIR = ROOT / "data" / "exports"
EXPORT_TABLES = ("dim_date", "dim_country", "dim_product", "dim_customer", "fact_sales")
BUILD_SCRIPTS = (
    "ddl/01_create_tables.sql",
    "transform/01_load_dimensions.sql",
    "transform/02_load_fact.sql",
)


def _run_script(con: duckdb.DuckDBPyConnection, relative_path: str) -> None:
    con.execute((SQL_DIR / relative_path).read_text(encoding="utf-8"))


def build_warehouse(result: CleanResult, db_path: Path = DEFAULT_DB) -> Path:
    """Replace the database file with a fresh star schema built from `result`."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    try:
        con.register("sales_df", result.sales)
        con.execute("CREATE TABLE stg_sales_clean AS SELECT * FROM sales_df")
        con.register("excluded_df", result.excluded)
        con.execute("CREATE TABLE stg_sales_excluded AS SELECT * FROM excluded_df")
        con.execute("CREATE TABLE stg_source_totals (raw_rows BIGINT, raw_revenue DECIMAL(14,2))")
        con.execute(
            "INSERT INTO stg_source_totals VALUES (?, ?)",
            [result.report["source_rows"], result.report["source_revenue"]],
        )
        for script in BUILD_SCRIPTS:
            _run_script(con, script)
    finally:
        con.close()
    return db_path


def run_checks(db_path: Path = DEFAULT_DB) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (orphan key counts, reconciliation totals) from the SQL check scripts."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        orphans = con.execute(
            (SQL_DIR / "checks" / "01_orphan_keys.sql").read_text(encoding="utf-8")
        ).df()
        recon = con.execute(
            (SQL_DIR / "checks" / "02_reconciliation.sql").read_text(encoding="utf-8")
        ).df()
    finally:
        con.close()
    return orphans, recon


def row_counts(db_path: Path = DEFAULT_DB) -> dict[str, int]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return {
            table: con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in EXPORT_TABLES
        }
    finally:
        con.close()


def export_tables(db_path: Path = DEFAULT_DB, out_dir: Path = EXPORT_DIR) -> list[Path]:
    """Write every star-schema table as CSV (safe default) and Parquet (optional)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        for table in EXPORT_TABLES:
            csv_path = out_dir / f"{table}.csv"
            parquet_path = out_dir / f"{table}.parquet"
            con.execute(f"COPY {table} TO '{csv_path.as_posix()}' (HEADER, DELIMITER ',')")
            con.execute(f"COPY {table} TO '{parquet_path.as_posix()}' (FORMAT PARQUET)")
            written += [csv_path, parquet_path]
    finally:
        con.close()
    return written
