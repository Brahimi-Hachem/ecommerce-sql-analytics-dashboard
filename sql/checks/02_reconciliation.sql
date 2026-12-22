-- Revenue and row reconciliation against the source file.
-- kept (fact_sales) + excluded (stg_sales_excluded) must equal the source totals.

SELECT
    (SELECT raw_rows FROM stg_source_totals) AS source_rows,
    (SELECT count(*) FROM fact_sales) AS fact_rows,
    (SELECT count(*) FROM stg_sales_excluded) AS excluded_rows,
    (SELECT raw_revenue FROM stg_source_totals) AS source_revenue,
    (SELECT coalesce(sum(line_amount), 0) FROM fact_sales) AS fact_revenue,
    (SELECT coalesce(sum(line_amount), 0) FROM stg_sales_excluded) AS excluded_revenue;
