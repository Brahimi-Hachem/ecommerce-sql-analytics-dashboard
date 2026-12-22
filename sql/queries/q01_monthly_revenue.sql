-- Q1. How does net revenue move month by month, and what are the month-over-month
--     and year-over-year growth rates?
-- Net revenue = sum of line_amount, so returns and adjustments reduce it.
-- is_partial_month: the data ends before the month does (the file stops on 9 Dec 2011).

WITH monthly AS (
    SELECT
        d.month_start,
        d.year_month,
        sum(f.line_amount) AS net_revenue,
        sum(f.line_amount) FILTER (WHERE NOT f.is_return) AS gross_sales,
        sum(-f.line_amount) FILTER (WHERE f.is_return) AS returns_value,
        count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders,
        count(DISTINCT f.customer_key) FILTER (WHERE f.customer_key <> -1) AS known_customers
    FROM fact_sales AS f
    JOIN dim_date AS d USING (date_key)
    GROUP BY d.month_start, d.year_month
)
SELECT
    year_month,
    round(net_revenue, 2) AS net_revenue,
    round(gross_sales, 2) AS gross_sales,
    round(returns_value, 2) AS returns_value,
    orders,
    known_customers,
    round(100.0 * (net_revenue - lag(net_revenue) OVER w)
          / nullif(lag(net_revenue) OVER w, 0), 2) AS mom_growth_pct,
    round(100.0 * (net_revenue - lag(net_revenue, 12) OVER w)
          / nullif(lag(net_revenue, 12) OVER w, 0), 2) AS yoy_growth_pct,
    (SELECT CAST(max(invoice_ts) AS DATE) FROM fact_sales)
        < CAST(month_start + INTERVAL 1 MONTH - INTERVAL 1 DAY AS DATE) AS is_partial_month
FROM monthly
WINDOW w AS (ORDER BY month_start)
ORDER BY month_start;
