# Data

Raw data and the DuckDB file are git-ignored. Do not commit them.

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

## Generated (git-ignored)
- `data/warehouse.duckdb`: the star schema and staging tables, rebuilt on each pipeline run.
- `data/exports/*.csv` and `*.parquet`: the five star-schema tables; the dashboard reads the Parquet files.
