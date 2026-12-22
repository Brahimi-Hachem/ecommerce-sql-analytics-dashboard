# ecommerce-sql-analytics-dashboard

[![CI](https://github.com/Brahimi-Hachem/ecommerce-sql-analytics-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/Brahimi-Hachem/ecommerce-sql-analytics-dashboard/actions)

About one million online retail transaction lines, cleaned, modelled as a DuckDB star schema, analysed in SQL and explored in a seven-page Streamlit dashboard. A personal practice project on public data.

**[Open the live dashboard](https://hachem-retail-analytics.streamlit.app)** (free hosting: if it is asleep, click "Yes, get this app back up!" and wait for it to start)

![Executive overview page of the dashboard](figures/01-executive-overview.png)

## Why I built this
I wanted one project that covers the whole path, from a raw spreadsheet to an app someone can use: cleaning, a SQL model, KPI definitions and a dashboard. This dataset suits that because it is messy in ordinary ways, with cancellations, missing customer IDs, postage and bank-fee lines, and two sheets that overlap. My rule was that the numbers must reconcile: what is kept plus what is excluded equals the source total.

## Key findings
Full history, 1 Dec 2009 to 9 Dec 2011. Money is in the source currency, which the file does not state.

- **Net revenue is 18.96M** over 39,513 orders. The best month is Nov 2011 (1.43M), 2.3% above Nov 2010.
- **22% of products make 80% of revenue** (1,038 of the 4,688 with positive net revenue).
- **A quarter of customers bring 70% of scored revenue.** The RFM "Champions" segment is 1,456 of 5,832 scored customers.
- **23.0% of a monthly cohort buys again the next month** (weighted by cohort size).
- **The United Kingdom is 85.5% of net revenue.** High revenue per customer elsewhere rests on very few customers (Netherlands 22, EIRE 3).

## Dashboard pages
| Page | What it shows |
|---|---|
| Home | One clickable card per page, each with a live number |
| Executive overview | KPI cards compared with the same dates a year earlier, monthly trend, takeaways, top markets and products |
| Sales trends | Monthly revenue with month-on-month and year-on-year growth, weekday by hour heatmap |
| Products and returns | Top products, Pareto curve, returns, single-product detail |
| Customers | RFM segments and cohort retention on full history |
| Countries | World and Europe maps, ranking, country profile |
| Data quality | Cleaning summary, reconciliation, KPI definitions |

The dashboard opens on the last 12 months (10 Dec 2010 to 9 Dec 2011), so its headline figures differ from the full-history findings above. Months cut by the selected dates are starred and compared like for like.

<details>
<summary>Screenshots of the other pages</summary>

![Home](figures/00-home.png)
![Sales trends](figures/02-sales-trends.png)
![Products and returns](figures/03-products-and-returns.png)
![Customers](figures/04-customers.png)
![Countries](figures/05-countries.png)
![Data quality and definitions](figures/06-data-quality.png)

</details>

## Architecture
```mermaid
flowchart LR
    A[UCI workbook<br/>two yearly sheets] --> B[clean.py<br/>pandas]
    B --> C[(DuckDB<br/>star schema)]
    C --> D[SQL checks<br/>orphans, reconciliation]
    C --> E[q01-q05 SQL<br/>CSV in outputs/]
    C --> F[Parquet exports]
    F --> G[Streamlit + Plotly]
    E --> G
```

The app loads the Parquet files into an in-memory DuckDB table and queries it for aggregates, which are cached by filter values. It reads the RFM segments and the data-quality report from `outputs/`.

### Star schema
One row in `fact_sales` is one invoice line. Lines without a customer point to `customer_key = -1`, so no foreign key is NULL.

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : date_key
    dim_customer ||--o{ fact_sales : customer_key
    dim_product ||--o{ fact_sales : product_key
    dim_country ||--o{ fact_sales : country_key

    fact_sales {
        bigint sales_line_key PK
        varchar invoice_no
        timestamp invoice_ts
        int date_key FK
        int customer_key FK
        int product_key FK
        int country_key FK
        int quantity
        decimal unit_price
        decimal line_amount
        bool is_return
        bool is_cancellation
    }
    dim_date {
        int date_key PK
        date date
        varchar year_month
        date month_start
    }
    dim_customer {
        int customer_key PK
        int customer_id
        bool is_known
        date first_activity_date
    }
    dim_product {
        int product_key PK
        varchar stock_code
        varchar description
    }
    dim_country {
        int country_key PK
        varchar country_name
    }
```

### Business questions
| Question | SQL | Result |
|---|---|---|
| How does net revenue move month by month? | [q01](sql/queries/q01_monthly_revenue.sql) | [CSV](outputs/q01_monthly_revenue.csv) |
| Which products make most of the revenue? | [q02](sql/queries/q02_top_products_pareto.sql) | [CSV](outputs/q02_top_products_pareto.csv) |
| Which customers fall into which RFM segment? | [q03](sql/queries/q03_rfm_segments.sql) | [CSV](outputs/q03_rfm_segments.csv) |
| How many of each monthly cohort keep buying? | [q04](sql/queries/q04_cohort_retention.sql) | [CSV](outputs/q04_cohort_retention.csv) |
| How do countries compare? | [q05](sql/queries/q05_country_performance.sql) | [CSV](outputs/q05_country_performance.csv) |

## Data quality decisions
| Issue | Decision | Effect |
|---|---|---|
| The two sheets overlap (1-9 Dec 2010) | Match on every column plus occurrence number, so real repeated lines inside a sheet survive | 22,523 of 1,067,371 rows removed |
| Postage, fees and other non-product codes | Exclude | 5,992 lines |
| Zero or missing price | Exclude | 5,938 lines |
| Quantity of 10,000 or more, either sign | Exclude as outliers | 13 lines |
| Returns and cancellations | Keep and flag; net revenue subtracts them | 17,971 lines, 2.4% of gross sales |
| No Customer ID | Keep for revenue, leave out of customer metrics | 227,090 lines (22%), 13.5% of net revenue |

Excluded lines stay in a `stg_sales_excluded` table, so revenue still reconciles: source 18,909,762.10 = kept 18,963,099.03 + excluded -53,336.93. Details are in [outputs/data_quality_report.md](outputs/data_quality_report.md).

**Reproducible RFM segments.** Many customers share the same purchase frequency, and `NTILE` splits tied rows in no guaranteed order, so segment counts could change between runs of the same query. Every `NTILE` ordering now ends with `customer_key`. A test runs the query twice and compares both results with the committed CSV.

## How to run
Requires Python 3.12. The Parquet files the dashboard reads are committed, so the app runs without
a build: `pip install -r requirements.txt`, then `streamlit run app/main.py`. To rebuild from the
source, the build downloads the dataset (about 45 MB) from UCI.

Windows (PowerShell):
```powershell
./tasks.ps1 setup    # creates .venv, installs the package with dev and app extras
./tasks.ps1 build    # download, clean, build DuckDB, check, export, run the SQL questions
./tasks.ps1 test     # ruff + pytest
./tasks.ps1 app      # dashboard at http://localhost:8501
```

Linux or macOS:
```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app]"
python -m ecommerce_sql_analytics.pipeline
ruff check . && pytest
streamlit run app/main.py
```

## Tests
- **What CI runs:** cleaning rules, star-schema row counts, orphan keys and reconciliation on a small synthetic workbook; and, on the committed Parquet files, dashboard KPIs against the SQL results and Streamlit `AppTest` runs of the pages.
- **Only after the build:** the checks that open `data/warehouse.duckdb` (integrity on the full warehouse, RFM reproducibility, one December comparison). CI skips them, so a green badge does not cover them.

## Project structure
```
src/ecommerce_sql_analytics/   download, cleaning, warehouse build, queries, pipeline
app/                           Streamlit dashboard: main.py, views/, core/
sql/ddl, sql/transform         star schema and loads
sql/checks, sql/queries        integrity checks and the five questions
tests/                         pytest
outputs/                       result CSVs and data-quality report (committed)
data/                          downloaded and generated data (git-ignored, except four Parquet files)
figures/                       dashboard screenshots
requirements.txt               pinned packages of the dashboard
```

## Limits
- One UK-based online retailer, 2009-2011. The patterns are not current.
- Dec 2011 is partial (the data ends on the 9th). `q01_monthly_revenue.csv` compares it with a full Dec 2010 (-41.95% year on year); the dashboard compares 1-9 Dec with 1-9 Dec (+9.7%).
- There are no invoices from 24 Dec 2010 to 3 Jan 2011. I have not verified the cause.
- Frequency ties are broken by customer ID, so customers with the same frequency can get different frequency scores.
- Excluded lines are not in any product or revenue figure.
- Per-customer figures in small countries rest on a handful of customers.
- The source does not state a currency; no currency conversion is applied.

## Next steps
- Run the pipeline in CI on a fixed sample and compare the five result files.
- Give tied customers the same RFM score and compare the segments.

## Licence and attribution
- Code: MIT (see [LICENSE](LICENSE)).
- Data: [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) by Daqing Chen, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). DOI [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D).
- Four Parquet files derived from it are in `data/exports/`. Changes made: cleaned, some lines excluded (see Data quality decisions), remodelled as a star schema and saved as Parquet. No endorsement by the creator or UCI is implied.
- The data, including these files and the result files in `outputs/`, is under CC BY 4.0, not MIT. See [data/README.md](data/README.md).

Built with AI assistance; design, review and final decisions by Hachem Brahimi.
