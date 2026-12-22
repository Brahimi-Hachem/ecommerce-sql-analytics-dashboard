"""Where the dashboard reads its inputs. The pipeline produces all of them."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPORTS = ROOT / "data" / "exports"
OUTPUTS = ROOT / "outputs"
Q03_RFM = OUTPUTS / "q03_rfm_segments.csv"
Q04_COHORTS = OUTPUTS / "q04_cohort_retention.csv"
DATA_QUALITY_JSON = OUTPUTS / "data_quality_report.json"
