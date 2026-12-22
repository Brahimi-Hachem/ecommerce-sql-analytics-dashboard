"""Same integrity checks on the full build. Skipped until the pipeline has run once."""

import pytest

from ecommerce_sql_analytics.warehouse import DEFAULT_DB, run_checks

pytestmark = pytest.mark.skipif(
    not DEFAULT_DB.exists(), reason="run python -m ecommerce_sql_analytics.pipeline first"
)


def test_full_build_has_no_orphans_and_reconciles():
    orphans, recon = run_checks(DEFAULT_DB)
    assert orphans["orphan_rows"].tolist() == [0, 0, 0, 0]
    row = recon.iloc[0]
    assert abs(row["source_revenue"] - row["fact_revenue"] - row["excluded_revenue"]) < 0.01
    assert row["source_rows"] == row["fact_rows"] + row["excluded_rows"]
    assert row["fact_rows"] == 1032905
