-- Q2. Which products bring in most of the net revenue, and does a small share of products
--     make up 80% of it (Pareto)?
-- Class A = products needed to reach 80% of total net revenue (in revenue order).
-- Only products with positive net revenue are ranked.

WITH product_revenue AS (
    SELECT
        p.stock_code,
        p.description,
        sum(f.line_amount) AS net_revenue,
        sum(f.quantity) FILTER (WHERE NOT f.is_return) AS units_sold
    FROM fact_sales AS f
    JOIN dim_product AS p USING (product_key)
    GROUP BY p.stock_code, p.description
    HAVING sum(f.line_amount) > 0
),
ranked AS (
    SELECT
        *,
        row_number() OVER (ORDER BY net_revenue DESC, stock_code) AS revenue_rank,
        sum(net_revenue) OVER (
            ORDER BY net_revenue DESC, stock_code ROWS UNBOUNDED PRECEDING
        ) AS cumulative_revenue,
        sum(net_revenue) OVER () AS total_revenue
    FROM product_revenue
)
SELECT
    revenue_rank,
    stock_code,
    description,
    round(net_revenue, 2) AS net_revenue,
    units_sold,
    round(100.0 * net_revenue / total_revenue, 3) AS share_pct,
    round(100.0 * cumulative_revenue / total_revenue, 2) AS cumulative_share_pct,
    CASE
        WHEN cumulative_revenue - net_revenue < 0.8 * total_revenue THEN 'A'
        ELSE 'B'
    END AS pareto_class
FROM ranked
ORDER BY revenue_rank;
