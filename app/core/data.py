"""DuckDB access to the star-schema Parquet exports.

The fact table is never loaded into pandas: it lives in an in-memory DuckDB table and every
query returns an aggregate (a few thousand rows at most). Results are cached by filter values.
Definitions follow core/metrics.py (KPI_DEFINITIONS) and the q01-q05 SQL files.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from core.paths import DATA_QUALITY_JSON, EXPORTS, Q03_RFM

DAY = dt.timedelta(days=1)

MAIN_COUNTRY_SQL = """
CREATE TABLE customer_main_country AS
WITH by_country AS (
    SELECT customer_key, country_key, sum(line_amount) AS amt
    FROM fact WHERE customer_key <> -1
    GROUP BY customer_key, country_key
),
ranked AS (
    SELECT customer_key, country_key,
           row_number() OVER (PARTITION BY customer_key ORDER BY amt DESC, country_key) AS rn
    FROM by_country
)
SELECT customer_key, country_key FROM ranked WHERE rn = 1
"""


def build_connection(exports: Path = EXPORTS) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB loaded once from the Parquet exports."""
    con = duckdb.connect(":memory:")
    for table, name in (
        ("fact_sales", "fact"),
        ("dim_country", "dim_country"),
        ("dim_product", "dim_product"),
        ("dim_customer", "dim_customer"),
    ):
        path = (exports / f"{table}.parquet").as_posix()
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet('{path}')")
    con.execute(MAIN_COUNTRY_SQL)
    return con


@st.cache_resource(show_spinner="Loading the star schema ...")
def connection() -> duckdb.DuckDBPyConnection:
    return build_connection()


def _q(sql: str, params: list | None = None) -> pd.DataFrame:
    cur = connection().cursor()
    try:
        return cur.execute(sql, params or []).df()
    finally:
        cur.close()


def _where(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> tuple[str, list]:
    """Inclusive date window on invoice_ts, optional country keys (empty tuple = all)."""
    params: list = [dt.datetime.combine(start, dt.time.min),
                    dt.datetime.combine(end + DAY, dt.time.min)]
    sql = "f.invoice_ts >= ? AND f.invoice_ts < ?"
    if keys:
        sql += f" AND f.country_key IN ({','.join('?' * len(keys))})"
        params += list(keys)
    return sql, params


@st.cache_data(show_spinner=False)
def bounds() -> tuple[dt.date, dt.date]:
    df = _q("SELECT CAST(min(invoice_ts) AS DATE) AS lo, CAST(max(invoice_ts) AS DATE) AS hi "
            "FROM fact")
    return pd.Timestamp(df.loc[0, "lo"]).date(), pd.Timestamp(df.loc[0, "hi"]).date()


@st.cache_data(show_spinner=False)
def country_lookup() -> pd.DataFrame:
    return _q("SELECT country_key, country_name AS country FROM dim_country ORDER BY country")


@st.cache_data(show_spinner=False, max_entries=128)
def country_keys(names: tuple[str, ...]) -> tuple[int, ...]:
    if not names:
        return ()
    df = country_lookup()
    return tuple(int(k) for k in df.loc[df.country.isin(names), "country_key"])


@st.cache_data(show_spinner=False, max_entries=512)
def totals(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> dict:
    w, p = _where(start, end, keys)
    df = _q(
        f"""
        SELECT
            CAST(coalesce(sum(f.line_amount), 0) AS DOUBLE) AS net_revenue,
            CAST(coalesce(sum(f.line_amount) FILTER (WHERE NOT f.is_return), 0) AS DOUBLE)
                AS gross_sales,
            CAST(coalesce(-sum(f.line_amount) FILTER (WHERE f.is_return), 0) AS DOUBLE)
                AS returns_value,
            count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders,
            CAST(coalesce(sum(f.quantity) FILTER (WHERE NOT f.is_return), 0) AS BIGINT)
                AS units_sold,
            count(DISTINCT f.customer_key) FILTER (WHERE f.customer_key <> -1) AS known_buyers,
            count(*) AS lines
        FROM fact f
        WHERE {w}
        """,
        p,
    )
    return {k: (v.item() if hasattr(v, "item") else v) for k, v in df.iloc[0].items()}


@st.cache_data(show_spinner=False, max_entries=32)
def customer_orders(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> pd.DataFrame:
    """Orders per known customer in the window (non-cancelled invoices)."""
    w, p = _where(start, end, keys)
    return _q(
        f"""
        SELECT f.customer_key, count(DISTINCT f.invoice_no) AS orders
        FROM fact f
        WHERE {w} AND f.customer_key <> -1 AND NOT f.is_cancellation
        GROUP BY f.customer_key
        """,
        p,
    )


@st.cache_data(show_spinner=False, max_entries=32)
def products(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> pd.DataFrame:
    """Per product in the window, sorted by net revenue. Pareto columns follow q02."""
    w, p = _where(start, end, keys)
    df = _q(
        f"""
        SELECT
            p.product_key, p.stock_code, p.description,
            CAST(sum(f.line_amount) AS DOUBLE) AS net_revenue,
            CAST(coalesce(sum(f.line_amount) FILTER (WHERE NOT f.is_return), 0) AS DOUBLE)
                AS gross_sales,
            CAST(coalesce(-sum(f.line_amount) FILTER (WHERE f.is_return), 0) AS DOUBLE)
                AS returns_value,
            CAST(coalesce(sum(f.quantity) FILTER (WHERE NOT f.is_return), 0) AS BIGINT)
                AS units_sold,
            count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders
        FROM fact f
        JOIN dim_product p USING (product_key)
        WHERE {w}
        GROUP BY p.product_key, p.stock_code, p.description
        """,
        p,
    )
    df = df.sort_values(["net_revenue", "stock_code"], ascending=[False, True])
    df = df.reset_index(drop=True)
    df["revenue_rank"] = range(1, len(df) + 1)
    positive = df[df.net_revenue > 0].copy()
    total = positive.net_revenue.sum()
    cum_before = positive.net_revenue.cumsum() - positive.net_revenue
    cls = pd.Series("B", index=positive.index)
    cls[cum_before < 0.8 * total] = "A"
    df["pareto_class"] = cls.reindex(df.index).fillna("")
    df["cumulative_share_pct"] = (df.net_revenue.clip(lower=0).cumsum()
                                  / max(total, 1e-9) * 100).where(df.net_revenue > 0)
    df["return_rate_pct"] = (100 * df.returns_value / df.gross_sales.where(df.gross_sales > 0))
    return df


@st.cache_data(show_spinner=False, max_entries=128)
def product_monthly(product_key: int, start: dt.date, end: dt.date,
                    keys: tuple[int, ...]) -> pd.DataFrame:
    w, p = _where(start, end, keys)
    return _q(
        f"""
        SELECT CAST(date_trunc('month', f.invoice_ts) AS DATE) AS month_start,
               CAST(sum(f.line_amount) AS DOUBLE) AS net_revenue
        FROM fact f
        WHERE {w} AND f.product_key = ?
        GROUP BY 1 ORDER BY 1
        """,
        p + [product_key],
    )


@st.cache_data(show_spinner=False, max_entries=32)
def monthly(keys: tuple[int, ...]) -> pd.DataFrame:
    """Full history by month for the country selection. Date filter is applied by the caller."""
    lo, hi = bounds()
    w, p = _where(lo, hi, keys)
    df = _q(
        f"""
        SELECT CAST(date_trunc('month', f.invoice_ts) AS DATE) AS month_start,
               CAST(sum(f.line_amount) AS DOUBLE) AS net_revenue,
               CAST(coalesce(sum(f.line_amount) FILTER (WHERE NOT f.is_return), 0) AS DOUBLE)
                   AS gross_sales,
               CAST(coalesce(-sum(f.line_amount) FILTER (WHERE f.is_return), 0) AS DOUBLE)
                   AS returns_value,
               count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders,
               CAST(coalesce(sum(f.quantity) FILTER (WHERE NOT f.is_return), 0) AS BIGINT)
                   AS units_sold,
               count(DISTINCT f.customer_key) FILTER (WHERE f.customer_key <> -1)
                   AS known_buyers
        FROM fact f
        WHERE {w}
        GROUP BY 1 ORDER BY 1
        """,
        p,
    )
    month_ends = [(pd.Timestamp(m) + pd.offsets.MonthEnd(0)).date() for m in df.month_start]
    df["is_partial"] = [hi < month_end for month_end in month_ends]
    df["year_month"] = pd.to_datetime(df.month_start).dt.strftime("%Y-%m")
    df["month_start"] = [pd.Timestamp(m).date() for m in df.month_start]
    return df


@st.cache_data(show_spinner=False, max_entries=64)
def weekday_hour(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> pd.DataFrame:
    w, p = _where(start, end, keys)
    return _q(
        f"""
        SELECT CAST(extract(isodow FROM f.invoice_ts) AS INTEGER) AS isodow,
               CAST(extract(hour FROM f.invoice_ts) AS INTEGER) AS hour,
               CAST(sum(f.line_amount) AS DOUBLE) AS net_revenue,
               count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders
        FROM fact f
        WHERE {w}
        GROUP BY 1, 2
        """,
        p,
    )


@st.cache_data(show_spinner=False, max_entries=64)
def countries(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> pd.DataFrame:
    w, p = _where(start, end, keys)
    df = _q(
        f"""
        SELECT c.country_key, c.country_name AS country,
            CAST(sum(f.line_amount) AS DOUBLE) AS net_revenue,
            CAST(coalesce(sum(f.line_amount) FILTER (WHERE NOT f.is_return), 0) AS DOUBLE)
                AS gross_sales,
            CAST(coalesce(-sum(f.line_amount) FILTER (WHERE f.is_return), 0) AS DOUBLE)
                AS returns_value,
            count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders,
            count(DISTINCT f.customer_key) FILTER (WHERE f.customer_key <> -1)
                AS known_customers
        FROM fact f
        JOIN dim_country c USING (country_key)
        WHERE {w}
        GROUP BY 1, 2
        """,
        p,
    )
    df["net_revenue_share_pct"] = 100 * df.net_revenue / df.net_revenue.sum()
    df["aov"] = df.net_revenue / df.orders.where(df.orders > 0)
    df["return_rate_pct"] = 100 * df.returns_value / df.gross_sales.where(df.gross_sales > 0)
    df["revenue_per_known_customer"] = (df.net_revenue
                                        / df.known_customers.where(df.known_customers > 0))
    return df.sort_values("net_revenue", ascending=False).reset_index(drop=True)


@st.cache_data(show_spinner=False, max_entries=32)
def cohorts(keys: tuple[int, ...]) -> pd.DataFrame:
    """Q4 logic on full history. With a country selection, only customers whose main country
    is selected are kept; their cohort month is unchanged (cohorts are never rebuilt)."""
    subset = ""
    params: list = []
    if keys:
        subset = (" AND f.customer_key IN (SELECT customer_key FROM customer_main_country "
                  f"WHERE country_key IN ({','.join('?' * len(keys))}))")
        params = list(keys)
    return _q(
        f"""
        WITH purchase_months AS (
            SELECT DISTINCT f.customer_key,
                   CAST(date_trunc('month', f.invoice_ts) AS DATE) AS activity_month
            FROM fact f
            WHERE f.customer_key <> -1 AND NOT f.is_return {subset}
        ),
        cohorts AS (
            SELECT customer_key, min(activity_month) AS cohort_month
            FROM purchase_months GROUP BY customer_key
        ),
        cohort_sizes AS (
            SELECT cohort_month, count(*) AS cohort_size FROM cohorts GROUP BY cohort_month
        ),
        cohort_activity AS (
            SELECT c.cohort_month,
                   date_diff('month', c.cohort_month, pm.activity_month) AS months_since_first,
                   count(DISTINCT pm.customer_key) AS active_customers
            FROM purchase_months pm JOIN cohorts c USING (customer_key)
            GROUP BY c.cohort_month, months_since_first
        )
        SELECT strftime(a.cohort_month, '%Y-%m') AS cohort_month, s.cohort_size,
               a.months_since_first, a.active_customers,
               round(100.0 * a.active_customers / s.cohort_size, 2) AS retention_pct
        FROM cohort_activity a JOIN cohort_sizes s USING (cohort_month)
        WHERE a.months_since_first BETWEEN 0 AND 12
        ORDER BY a.cohort_month, a.months_since_first
        """,
        params,
    )


@st.cache_data(show_spinner=False)
def rfm() -> pd.DataFrame:
    """Q3 segments (full history, scores never recomputed) with each customer's main country."""
    seg = pd.read_csv(Q03_RFM)
    main = _q(
        """
        SELECT m.customer_key AS customer_id, c.country_name AS main_country
        FROM customer_main_country m JOIN dim_country c USING (country_key)
        """
    )
    return seg.merge(main, on="customer_id", how="left")


@st.cache_data(show_spinner=False)
def reconciliation_live() -> dict:
    df = _q("SELECT CAST(sum(line_amount) AS DOUBLE) AS net, count(*) AS rows FROM fact")
    return {"fact_net": float(df.loc[0, "net"]), "fact_rows": int(df.loc[0, "rows"])}


def data_quality() -> dict:
    return json.loads(DATA_QUALITY_JSON.read_text(encoding="utf-8"))
