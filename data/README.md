# Data

The raw workbook, the CSV exports and the DuckDB file are git-ignored. Do not commit them.
Four Parquet exports in `data/exports/` are committed, so that the dashboard can be hosted and
the dashboard tests can run without rebuilding: `fact_sales.parquet`, `dim_country.parquet`,
`dim_product.parquet` and `dim_customer.parquet` (about 11.5 MB). These are the files the app reads.

## Source
- Dataset: Online Retail II, UCI Machine Learning Repository (dataset 502)
  https://archive.ics.uci.edu/dataset/502/online+retail+ii
- Donor: Daqing Chen
- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0)
  https://creativecommons.org/licenses/by/4.0/
- Date range in the file: 1 Dec 2009 to 9 Dec 2011
- Download: `python -m ecommerce_sql_analytics.download` (or `./tasks.ps1 build`, which calls it).
  The script fetches the zip, extracts `online_retail_II.xlsx` into `data/raw/`, and writes
  `data/raw/manifest.json` (download date and SHA-256 of both files).

## Generated
- `data/warehouse.duckdb` (ignored): the star schema and staging tables, rebuilt on each pipeline run.
- `data/exports/*.csv` (ignored) and `*.parquet`: the five star-schema tables. Four Parquet files
  are committed (listed above); `dim_date.parquet` is ignored because the app does not read it.

## Attribution for the committed files
Derived from Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5CG6D

- Creator: Daqing Chen
- Dataset page: https://archive.ics.uci.edu/dataset/502/online+retail+ii
- Licence: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/
- Changes made: cleaned (overlap between the two sheets removed), non-product codes, zero or
  missing prices and quantity outliers excluded, remodelled as a star schema with added keys and
  flags, and saved as Parquet.
- No endorsement by the creator or UCI is implied.

These data files are licensed under CC BY 4.0, not under the MIT licence that covers the code.
