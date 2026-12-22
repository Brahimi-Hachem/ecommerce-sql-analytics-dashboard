"""Run the business-question SQL files in sql/queries/ and save each result as CSV."""

from __future__ import annotations

from pathlib import Path

import duckdb

from ecommerce_sql_analytics.warehouse import DEFAULT_DB, ROOT

QUERY_DIR = ROOT / "sql" / "queries"
OUTPUT_DIR = ROOT / "outputs"


def run_queries(db_path: Path = DEFAULT_DB, out_dir: Path = OUTPUT_DIR) -> dict[str, int]:
    """Return {result file name: row count}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        for sql_file in sorted(QUERY_DIR.glob("*.sql")):
            df = con.execute(sql_file.read_text(encoding="utf-8")).df()
            df.to_csv(out_dir / f"{sql_file.stem}.csv", index=False)
            counts[sql_file.stem] = len(df)
    finally:
        con.close()
    return counts
