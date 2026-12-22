"""Page 6: data quality, reconciliation and KPI definitions. Not filtered."""

from __future__ import annotations

import streamlit as st

from core import data, metrics, theme
from core.filters import page_setup

page_setup("none", "quality")
theme.page_header("Data quality and definitions", "Can you trust the numbers",
                  "Cleaning, reconciliation to the source file, and how each number is defined.",
                  ("Not affected by the filters",))

dq = data.data_quality()
live = data.reconciliation_live()
kept_rev = dq["kept_revenue"]
kept_rows = dq["kept_rows"]
missing_share = 100 * dq["missing_customer_rows_kept"] / kept_rows
missing_rev_share = 100 * dq["missing_customer_revenue_kept"] / kept_rev

theme.kpi_grid([
    theme.kpi_card("Fact rows", theme.fmt_int(live["fact_rows"]), None,
                   f"Report: {kept_rows:,}"),
    theme.kpi_card("Net revenue (fact)", theme.fmt_money(live["fact_net"]), None,
                   "Live sum from the Parquet export"),
    theme.kpi_card("Lines without Customer ID", theme.fmt_pct(missing_share), None,
                   f"{dq['missing_customer_rows_kept']:,} lines; "
                   f"{theme.fmt_pct(missing_rev_share)} of net revenue"),
    theme.kpi_card("Excluded lines", theme.fmt_int(dq["excluded_rows"]), None,
                   "Kept in stg_sales_excluded, not in any figure"),
])

left, right = st.columns(2, gap="small")
with left, theme.card("cleaning"):
    theme.card_head(f"{kept_rows:,} of {dq['source_rows']:,} lines are kept",
                    "Cleaning summary")
    steps = [
        ("Rows per sheet, 2009-2010", dq["sheet_rows"]["Year 2009-2010"]),
        ("Rows per sheet, 2010-2011", dq["sheet_rows"]["Year 2010-2011"]),
        ("Cross-sheet overlap removed", -dq["overlap_rows_removed"]),
        ("Lines after overlap", dq["source_rows"]),
        ("Excluded: non-product codes", -dq["excluded_by_reason"]["non_product_code"]["rows"]),
        ("Excluded: zero or missing prices",
         -dq["excluded_by_reason"]["non_positive_price"]["rows"]),
        ("Excluded: quantity outliers (|qty| ≥ 10,000)",
         -dq["excluded_by_reason"]["quantity_outlier"]["rows"]),
        ("Sales lines kept (fact_sales)", kept_rows),
    ]
    theme.table(["Step", "Rows"], [[step, f"{v:,}"] for step, v in steps], numeric={1})
    theme.footnote(f"Exact repeats inside one sheet are kept "
                   f"({dq['exact_repeats_within_sheets_kept']:,}): they may be real repeat "
                   "lines. Returns and cancellations are kept and flagged.")

with right, theme.card("recon"):
    gap = round(kept_rev + dq["excluded_revenue"] - dq["source_revenue"], 2)
    live_gap = round(live["fact_net"] - kept_rev, 2)
    theme.card_head("The figures reconcile to the source file"
                    if abs(gap) < 0.005 and abs(live_gap) < 0.005
                    else "The figures do not fully reconcile", "Reconciliation, revenue")
    rec = [
        ("Source revenue (all lines)", dq["source_revenue"]),
        ("Kept in fact_sales", kept_rev),
        ("Excluded", dq["excluded_revenue"]),
        ("Kept + excluded minus source", gap),
        ("Live fact sum minus report", live_gap),
    ]
    theme.table(["Check", "Value"], [[c, f"{v + 0.0:,.2f}".replace("-0.00", "0.00")]
                                     for c, v in rec], numeric={1})
    theme.footnote("Zero differences mean the figures reconcile. Values are in the source "
                   "currency, which the file does not state.")

theme.section("KPI definitions")
with theme.card("defs"):
    defs = "".join(f"<div><b>{theme.escape(term)}</b>{theme.escape(text)}</div>"
                   for term, text in metrics.KPI_DEFINITIONS)
    theme.html(f'<div class="defs">{defs}</div>')

theme.section("Caveats that apply to every page")
with theme.card("caveats"):
    st.markdown(
        "- **Currency:** not stated in the source. No currency symbol is printed anywhere.\n"
        "- **Dec 2011 is partial:** the file ends on 9 Dec 2011. It is compared only with "
        "1-9 Dec 2010. The pipeline's q01 CSV compares the full Dec 2010 with the partial "
        "Dec 2011 in its YoY column; this dashboard does not use that comparison.\n"
        "- **Dec 2009 cohort:** includes customers who already existed before the data starts.\n"
        "- **Customers:** 22% of lines have no Customer ID; they count in revenue but not in any "
        "customer metric.\n"
        "- **RFM ties:** scores are broken by customer ID, so the quintiles are reproducible.\n"
        "- **Returns:** included in net revenue, shown separately as returns value.\n"
        "- **Scope:** one UK-based online retailer, 2009-2011. Not current, not a forecast."
    )
