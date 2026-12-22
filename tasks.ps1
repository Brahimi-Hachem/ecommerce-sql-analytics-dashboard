param([Parameter(Position=0)][ValidateSet("setup","lint","test","build","app")][string]$Task = "test")
switch ($Task) {
  "setup" { py -3.12 -m venv .venv; .\.venv\Scripts\python -m pip install -e ".[dev,app]" }
  "lint"  { .\.venv\Scripts\ruff check . }
  "test"  { .\.venv\Scripts\ruff check .; .\.venv\Scripts\python -m pytest }
  "build" { .\.venv\Scripts\python -m ecommerce_sql_analytics.pipeline }
  "app"   { .\.venv\Scripts\python -m streamlit run app\main.py }
}
