-- Orphan foreign keys in fact_sales. Every count must be 0.

SELECT 'date_key' AS foreign_key, count(*) AS orphan_rows
FROM fact_sales AS f
LEFT JOIN dim_date AS d ON d.date_key = f.date_key
WHERE d.date_key IS NULL
UNION ALL
SELECT 'customer_key', count(*)
FROM fact_sales AS f
LEFT JOIN dim_customer AS d ON d.customer_key = f.customer_key
WHERE d.customer_key IS NULL
UNION ALL
SELECT 'product_key', count(*)
FROM fact_sales AS f
LEFT JOIN dim_product AS d ON d.product_key = f.product_key
WHERE d.product_key IS NULL
UNION ALL
SELECT 'country_key', count(*)
FROM fact_sales AS f
LEFT JOIN dim_country AS d ON d.country_key = f.country_key
WHERE d.country_key IS NULL;
