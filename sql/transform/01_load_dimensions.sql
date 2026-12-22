-- Load dimension tables from the cleaned staging table stg_sales_clean.

INSERT INTO dim_date
WITH bounds AS (
    SELECT min(invoice_ts)::DATE AS d0, max(invoice_ts)::DATE AS d1 FROM stg_sales_clean
),
days AS (
    SELECT CAST(unnest(generate_series(d0, d1, INTERVAL 1 DAY)) AS DATE) AS d FROM bounds
)
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
    d AS date,
    CAST(year(d) AS SMALLINT),
    CAST(quarter(d) AS TINYINT),
    CAST(month(d) AS TINYINT),
    monthname(d),
    strftime(d, '%Y-%m'),
    CAST(date_trunc('month', d) AS DATE),
    dayname(d),
    dayofweek(d) IN (0, 6)
FROM days;

INSERT INTO dim_country
SELECT row_number() OVER (ORDER BY country_name) AS country_key, country_name
FROM (SELECT DISTINCT country AS country_name FROM stg_sales_clean);

INSERT INTO dim_product
WITH name_counts AS (
    SELECT stock_code, description, count(*) AS n
    FROM stg_sales_clean
    WHERE description <> ''
    GROUP BY 1, 2
),
best_name AS (
    -- description breaks ties, so the chosen name is the same on every build
    SELECT stock_code, arg_max(description, struct_pack(n := n, d := description)) AS description
    FROM name_counts
    GROUP BY 1
)
SELECT
    row_number() OVER (ORDER BY codes.stock_code) AS product_key,
    codes.stock_code,
    best_name.description
FROM (SELECT DISTINCT stock_code FROM stg_sales_clean) AS codes
LEFT JOIN best_name ON best_name.stock_code = codes.stock_code;

INSERT INTO dim_customer
SELECT
    CAST(customer_id AS INTEGER) AS customer_key,
    CAST(customer_id AS INTEGER) AS customer_id,
    TRUE AS is_known,
    CAST(min(invoice_ts) AS DATE) AS first_activity_date
FROM stg_sales_clean
WHERE customer_id IS NOT NULL
GROUP BY customer_id;

INSERT INTO dim_customer VALUES (-1, NULL, FALSE, NULL);
