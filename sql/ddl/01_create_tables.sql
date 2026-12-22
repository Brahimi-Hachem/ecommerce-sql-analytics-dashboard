-- Star schema DDL for UCI Online Retail II (DuckDB).
-- Grain of fact_sales: one row per invoice line that passed the cleaning rules.
-- Unknown customers use customer_key = -1 (the row is inserted in 01_load_dimensions.sql).

CREATE TABLE dim_date (
    date_key     INTEGER PRIMARY KEY,   -- yyyymmdd
    date         DATE NOT NULL UNIQUE,
    year         SMALLINT NOT NULL,
    quarter      TINYINT NOT NULL,
    month        TINYINT NOT NULL,
    month_name   VARCHAR NOT NULL,
    year_month   VARCHAR NOT NULL,      -- 'YYYY-MM', sorts correctly as text
    month_start  DATE NOT NULL,
    day_name     VARCHAR NOT NULL,
    is_weekend   BOOLEAN NOT NULL
);

CREATE TABLE dim_country (
    country_key  INTEGER PRIMARY KEY,
    country_name VARCHAR NOT NULL UNIQUE
);

CREATE TABLE dim_product (
    product_key  INTEGER PRIMARY KEY,
    stock_code   VARCHAR NOT NULL UNIQUE,
    description  VARCHAR                -- most frequent description for the code
);

CREATE TABLE dim_customer (
    customer_key        INTEGER PRIMARY KEY,   -- = Customer ID; -1 = unknown customer
    customer_id         INTEGER,               -- NULL for the unknown row
    is_known            BOOLEAN NOT NULL,
    first_activity_date DATE                   -- first invoice date seen for this customer
);

CREATE TABLE fact_sales (
    sales_line_key  BIGINT PRIMARY KEY,
    invoice_no      VARCHAR NOT NULL,
    invoice_ts      TIMESTAMP NOT NULL,
    date_key        INTEGER NOT NULL REFERENCES dim_date (date_key),
    customer_key    INTEGER NOT NULL REFERENCES dim_customer (customer_key),
    product_key     INTEGER NOT NULL REFERENCES dim_product (product_key),
    country_key     INTEGER NOT NULL REFERENCES dim_country (country_key),
    quantity        INTEGER NOT NULL,   -- negative for returns and adjustments
    unit_price      DECIMAL(12,2) NOT NULL,
    line_amount     DECIMAL(14,2) NOT NULL,   -- quantity * unit_price, negative for returns
    is_return       BOOLEAN NOT NULL,
    is_cancellation BOOLEAN NOT NULL
);
