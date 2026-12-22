-- Q4. Of the known customers whose first purchase fell in a given month (the cohort),
--     what share bought again N months later?
-- Purchase = a line that is not a return or adjustment. Month 0 = the cohort month.
-- Retention is per cohort, so the latest cohorts have fewer months of history.
-- Months are shown for 0 to 12.

WITH purchase_months AS (
    SELECT DISTINCT
        f.customer_key,
        CAST(date_trunc('month', f.invoice_ts) AS DATE) AS activity_month
    FROM fact_sales AS f
    WHERE f.customer_key <> -1 AND NOT f.is_return
),
cohorts AS (
    SELECT customer_key, min(activity_month) AS cohort_month
    FROM purchase_months
    GROUP BY customer_key
),
cohort_sizes AS (
    SELECT cohort_month, count(*) AS cohort_size
    FROM cohorts
    GROUP BY cohort_month
),
cohort_activity AS (
    SELECT
        c.cohort_month,
        date_diff('month', c.cohort_month, pm.activity_month) AS months_since_first,
        count(DISTINCT pm.customer_key) AS active_customers
    FROM purchase_months AS pm
    JOIN cohorts AS c USING (customer_key)
    GROUP BY c.cohort_month, months_since_first
)
SELECT
    strftime(a.cohort_month, '%Y-%m') AS cohort_month,
    s.cohort_size,
    a.months_since_first,
    a.active_customers,
    round(100.0 * a.active_customers / s.cohort_size, 2) AS retention_pct
FROM cohort_activity AS a
JOIN cohort_sizes AS s USING (cohort_month)
WHERE a.months_since_first BETWEEN 0 AND 12
ORDER BY a.cohort_month, a.months_since_first;
