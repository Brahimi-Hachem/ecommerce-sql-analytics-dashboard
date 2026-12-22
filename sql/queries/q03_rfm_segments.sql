-- Q3. Which known customers are the most valuable, and how do they split into RFM segments?
-- Snapshot date = day after the last invoice date in the data.
-- Recency = days since last non-cancelled purchase; Frequency = distinct non-cancelled invoices;
-- Monetary = net revenue. Scores are quintiles (NTILE 5, 5 = best).
-- Limit: many customers share the same frequency (often 1), so frequency bins are partly
-- arbitrary there. Customers with net revenue <= 0 (returns only) are not scored.

WITH purchases AS (
    SELECT
        f.customer_key,
        f.invoice_no,
        CAST(f.invoice_ts AS DATE) AS purchase_date,
        f.line_amount,
        f.is_cancellation
    FROM fact_sales AS f
    WHERE f.customer_key <> -1
),
customer_base AS (
    SELECT
        customer_key,
        (SELECT CAST(max(invoice_ts) AS DATE) + 1 FROM fact_sales)
            - max(purchase_date) FILTER (WHERE NOT is_cancellation) AS recency_days,
        count(DISTINCT invoice_no) FILTER (WHERE NOT is_cancellation) AS frequency,
        sum(line_amount) AS monetary
    FROM purchases
    GROUP BY customer_key
),
scored AS (
    SELECT
        customer_key,
        recency_days,
        frequency,
        monetary,
        -- customer_key breaks ties, so the quintile split is deterministic
        ntile(5) OVER (ORDER BY recency_days DESC, customer_key) AS r_score,
        ntile(5) OVER (ORDER BY frequency, customer_key) AS f_score,
        ntile(5) OVER (ORDER BY monetary, customer_key) AS m_score
    FROM customer_base
    WHERE monetary > 0 AND recency_days IS NOT NULL
)
SELECT
    customer_key AS customer_id,
    recency_days,
    frequency,
    round(monetary, 2) AS monetary,
    r_score,
    f_score,
    m_score,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal'
        WHEN r_score >= 4 AND f_score <= 2 THEN 'New or promising'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At risk'
        WHEN r_score <= 2 AND f_score <= 2 THEN 'Hibernating'
        ELSE 'Needs attention'
    END AS segment
FROM scored
ORDER BY monetary DESC, customer_id;
