"""Load, combine and clean the UCI Online Retail II workbook.

Source: UCI Online Retail II, CC BY 4.0. See data/README.md.

Exclusion rules (first match wins; excluded lines are kept in a separate table so the
source revenue still reconciles):
1. non_product_code: StockCode is not a product code (postage, bank fees, discounts,
   test codes, vouchers, adjustments).
2. non_positive_price: Price is zero, negative or missing (free items, write-offs).
3. quantity_outlier: |Quantity| >= QUANTITY_OUTLIER_THRESHOLD (data-entry errors).

Kept and flagged, not excluded:
- is_return: negative quantity or a cancellation invoice (invoice number starts with "C").
  Net revenue is therefore net of returns.
- is_missing_customer: no Customer ID. Stored with customer_key = -1 in the warehouse.

Overlap: the two workbook sheets share 1-9 December 2010. A line is matched on every column
plus its occurrence number inside its sheet, so a line that appears twice in both sheets is
kept twice (not four times), while genuine repeated lines inside one sheet are kept.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SHEET_NAMES = ("Year 2009-2010", "Year 2010-2011")
SOURCE_COLUMNS = {
    "Invoice": "invoice_no",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_ts",
    "Price": "unit_price",
    "Customer ID": "customer_id",
    "Country": "country",
}
KEY_COLUMNS = list(SOURCE_COLUMNS.values())
PRODUCT_CODE_PATTERN = r"^\d{5}[A-Z]{0,2}$"
QUANTITY_OUTLIER_THRESHOLD = 10_000
EXCLUSION_REASONS = ("non_product_code", "non_positive_price", "quantity_outlier")
SHEET_DTYPES = {"Invoice": str, "StockCode": str, "Description": str, "Country": str}


@dataclass(frozen=True)
class CleanResult:
    sales: pd.DataFrame  # kept lines, one row per invoice line
    excluded: pd.DataFrame  # excluded lines, with exclusion_reason
    report: dict  # data-quality counts and totals


def read_sheets(workbook: Path) -> dict[str, pd.DataFrame]:
    """Read both yearly sheets from the downloaded workbook."""
    return pd.read_excel(workbook, sheet_name=list(SHEET_NAMES), dtype=SHEET_DTYPES)


def _union_sheets(sheets: dict[str, pd.DataFrame], report: dict) -> pd.DataFrame:
    frames = []
    within_sheet_repeats = 0
    report["sheet_rows"] = {}
    for name in SHEET_NAMES:
        df = sheets[name].rename(columns=SOURCE_COLUMNS).copy()
        report["sheet_rows"][name] = len(df)
        df["source_sheet"] = name
        df["occurrence"] = df.groupby(KEY_COLUMNS, dropna=False).cumcount()
        within_sheet_repeats += int((df["occurrence"] > 0).sum())
        frames.append(df)
    combined = pd.concat(frames, ignore_index=True)
    union = combined.drop_duplicates(subset=[*KEY_COLUMNS, "occurrence"], keep="first")
    report["overlap_rows_removed"] = len(combined) - len(union)
    report["exact_repeats_within_sheets_kept"] = within_sheet_repeats
    return union.drop(columns="occurrence").reset_index(drop=True)


def _normalise(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["invoice_no"] = out["invoice_no"].fillna("").str.strip()
    out["stock_code"] = out["stock_code"].fillna("").str.strip().str.upper()
    out["description"] = out["description"].fillna("").str.strip()
    out["country"] = out["country"].fillna("Unknown").str.strip()
    out["customer_id"] = out["customer_id"].astype("Int64")
    out["quantity"] = out["quantity"].astype("int64")
    out["unit_price"] = out["unit_price"].astype(float)
    out["invoice_ts"] = pd.to_datetime(out["invoice_ts"])
    return out


def _flag(out: pd.DataFrame) -> pd.DataFrame:
    out["is_cancellation"] = out["invoice_no"].str.startswith("C")
    out["is_return"] = out["is_cancellation"] | (out["quantity"] < 0)
    out["is_missing_customer"] = out["customer_id"].isna()
    out["line_amount"] = (out["quantity"] * out["unit_price"]).round(2)
    conditions = [
        ~out["stock_code"].str.match(PRODUCT_CODE_PATTERN),
        ~(out["unit_price"] > 0),
        out["quantity"].abs() >= QUANTITY_OUTLIER_THRESHOLD,
    ]
    out["exclusion_reason"] = np.select(conditions, EXCLUSION_REASONS, default="")
    return out


def _reason_totals(excluded: pd.DataFrame, reason: str) -> dict:
    subset = excluded[excluded["exclusion_reason"] == reason]
    return {"rows": int(len(subset)), "revenue": round(float(subset["line_amount"].sum()), 2)}


def _summarise(all_lines: pd.DataFrame, kept: pd.DataFrame, report: dict) -> None:
    excluded = all_lines[all_lines["exclusion_reason"] != ""]
    report.update(
        {
            "source_rows": len(all_lines),
            "source_revenue": round(float(all_lines["line_amount"].sum()), 2),
            "kept_rows": len(kept),
            "kept_revenue": round(float(kept["line_amount"].sum()), 2),
            "excluded_rows": len(excluded),
            "excluded_revenue": round(float(excluded["line_amount"].sum()), 2),
            "excluded_by_reason": {
                reason: _reason_totals(excluded, reason) for reason in EXCLUSION_REASONS
            },
            "return_rows_kept": int(kept["is_return"].sum()),
            "return_revenue_kept": round(
                float(kept.loc[kept["is_return"], "line_amount"].sum()), 2
            ),
            "cancellation_invoice_rows_kept": int(kept["is_cancellation"].sum()),
            "missing_customer_rows_kept": int(kept["is_missing_customer"].sum()),
            "missing_customer_revenue_kept": round(
                float(kept.loc[kept["is_missing_customer"], "line_amount"].sum()), 2
            ),
            "distinct_invoices_kept": int(kept["invoice_no"].nunique()),
            "distinct_customers_kept": int(kept["customer_id"].nunique()),
            "distinct_products_kept": int(kept["stock_code"].nunique()),
            "distinct_countries_kept": int(kept["country"].nunique()),
            "invoice_date_min": str(kept["invoice_ts"].min()),
            "invoice_date_max": str(kept["invoice_ts"].max()),
        }
    )


def build_sales(sheets: dict[str, pd.DataFrame]) -> CleanResult:
    """Combine the yearly sheets, apply the cleaning rules and build the data-quality report."""
    report: dict = {}
    union = _union_sheets(sheets, report)
    all_lines = _flag(_normalise(union))
    kept = all_lines[all_lines["exclusion_reason"] == ""].drop(columns="exclusion_reason")
    excluded = all_lines[all_lines["exclusion_reason"] != ""]
    _summarise(all_lines, kept, report)
    return CleanResult(
        sales=kept.reset_index(drop=True),
        excluded=excluded.reset_index(drop=True),
        report=report,
    )


def write_report(report: dict, out_dir: Path) -> Path:
    """Write the data-quality report as Markdown (human) next to a JSON copy (machine)."""
    import json

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "data_quality_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    lines = [
        "# Data quality report: UCI Online Retail II",
        "",
        "Generated by `python -m ecommerce_sql_analytics.pipeline`. Source licence: CC BY 4.0.",
        "",
        "## Combining the two sheets",
        "- Rows per sheet: "
        + ", ".join(f"{k}: {v:,}" for k, v in report["sheet_rows"].items()),
        f"- Raw rows in the workbook: {sum(report['sheet_rows'].values()):,}",
        f"- Rows removed as cross-sheet overlap: {report['overlap_rows_removed']:,}",
        f"- Exact repeats inside one sheet (kept, could be real repeat lines): "
        f"{report['exact_repeats_within_sheets_kept']:,}",
        "",
        "## Exclusions (lines kept in `stg_sales_excluded`)",
        "| Reason | Rows | Revenue (source currency) |",
        "|---|---:|---:|",
    ]
    for reason, vals in report["excluded_by_reason"].items():
        lines.append(f"| {reason} | {vals['rows']:,} | {vals['revenue']:,.2f} |")
    lines += [
        f"| **Total excluded** | **{report['excluded_rows']:,}** | "
        f"**{report['excluded_revenue']:,.2f}** |",
        "",
        "## Kept in the star schema",
        f"- Lines after removing the overlap: {report['source_rows']:,}",
        f"- Sales lines kept: {report['kept_rows']:,}",
        f"- Net revenue kept: {report['kept_revenue']:,.2f}",
        f"- Return / adjustment lines kept: {report['return_rows_kept']:,} "
        f"(value {report['return_revenue_kept']:,.2f}); cancellation-invoice lines: "
        f"{report['cancellation_invoice_rows_kept']:,}",
        f"- Lines without Customer ID kept: {report['missing_customer_rows_kept']:,} "
        f"(revenue {report['missing_customer_revenue_kept']:,.2f}), stored as customer_key -1",
        f"- Distinct invoices: {report['distinct_invoices_kept']:,}; customers: "
        f"{report['distinct_customers_kept']:,}; products: {report['distinct_products_kept']:,}; "
        f"countries: {report['distinct_countries_kept']:,}",
        f"- Invoice date range: {report['invoice_date_min']} to {report['invoice_date_max']}",
        "",
        "## Reconciliation",
        f"- Source revenue (all lines) = kept + excluded: {report['source_revenue']:,.2f} = "
        f"{report['kept_revenue']:,.2f} + {report['excluded_revenue']:,.2f}",
        "- The warehouse check (`sql/checks/02_reconciliation.sql`) repeats this on the DuckDB "
        "tables.",
        "",
    ]
    path = out_dir / "data_quality_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
