-- Q5. Which countries bring the most net revenue, and how do they compare on order value,
--     returns and revenue per known customer?
-- Net revenue includes lines without a Customer ID; per-customer figures use known customers only.
-- avg_order_value = net revenue / non-cancelled invoices (an approximation, returns are in revenue).

WITH by_country AS (
    SELECT
        c.country_name AS country,
        sum(f.line_amount) AS net_revenue,
        sum(f.line_amount) FILTER (WHERE NOT f.is_return) AS gross_sales,
        sum(-f.line_amount) FILTER (WHERE f.is_return) AS returns_value,
        count(DISTINCT f.invoice_no) FILTER (WHERE NOT f.is_cancellation) AS orders,
        count(DISTINCT f.customer_key) FILTER (WHERE f.customer_key <> -1) AS known_customers
    FROM fact_sales AS f
    JOIN dim_country AS c USING (country_key)
    GROUP BY c.country_name
)
SELECT
    RANK() OVER (ORDER BY net_revenue DESC) AS revenue_rank,
    country,
    round(net_revenue, 2) AS net_revenue,
    round(100.0 * net_revenue / sum(net_revenue) OVER (), 2) AS revenue_share_pct,
    orders,
    known_customers,
    round(net_revenue / nullif(orders, 0), 2) AS avg_order_value,
    round(100.0 * returns_value / nullif(gross_sales, 0), 2) AS return_rate_pct,
    round(net_revenue / nullif(known_customers, 0), 2) AS revenue_per_known_customer
FROM by_country
ORDER BY revenue_rank, country;
