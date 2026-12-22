-- Load fact_sales: one row per cleaned invoice line, keys resolved to the dimensions.

INSERT INTO fact_sales
SELECT
    row_number() OVER (
        ORDER BY s.invoice_ts, s.invoice_no, s.stock_code, s.quantity, s.unit_price
    ) AS sales_line_key,
    s.invoice_no,
    s.invoice_ts,
    CAST(strftime(CAST(s.invoice_ts AS DATE), '%Y%m%d') AS INTEGER) AS date_key,
    COALESCE(CAST(s.customer_id AS INTEGER), -1) AS customer_key,
    p.product_key,
    c.country_key,
    s.quantity,
    CAST(s.unit_price AS DECIMAL(12,2)),
    CAST(s.line_amount AS DECIMAL(14,2)),
    s.is_return,
    s.is_cancellation
FROM stg_sales_clean AS s
JOIN dim_product AS p ON p.stock_code = s.stock_code
JOIN dim_country AS c ON c.country_name = s.country;
