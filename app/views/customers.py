"""Page 4: customers. RFM segments and cohort retention always use the full history.

The country selection (sidebar) only keeps customers whose main country is selected. Scores
are never recomputed for that subset, and the date filter does not apply on this page.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core import charts, data, metrics, theme
from core.filters import page_setup

SEGMENT_ORDER = ["Champions", "Loyal", "New or promising", "Needs attention", "At risk",
                 "Hibernating"]
SEGMENT_RULES = {
    "Champions": "R ≥ 4 and F ≥ 4",
    "Loyal": "R ≥ 3 and F ≥ 3 (not Champions)",
    "New or promising": "R ≥ 4 and F ≤ 2",
    "At risk": "R ≤ 2 and F ≥ 3",
    "Hibernating": "R ≤ 2 and F ≤ 2",
    "Needs attention": "Everything else",
}

f = page_setup("country", "customers")
theme.page_header("Customers", "Who buys and who comes back",
                  "RFM segments and monthly cohorts of known customers.",
                  ("Full history, Dec 2009 to 9 Dec 2011", "Known Customer IDs only",
                   f.country_label))

seg_all = data.rfm()
seg = seg_all[seg_all.main_country.isin(f.countries)] if f.countries else seg_all
if f.countries:
    st.caption(f"Selection: customers whose main country is {f.country_label}. "
               f"{len(seg):,} of {len(seg_all):,} scored customers.")

if seg.empty:
    st.info("No scored customers have a main country in this selection.")
else:
    summary = (seg.groupby("segment")
               .agg(customers=("customer_id", "size"), scored_revenue=("monetary", "sum"),
                    avg_recency=("recency_days", "mean"), avg_frequency=("frequency", "mean"),
                    avg_monetary=("monetary", "mean"))
               .reindex(SEGMENT_ORDER).dropna(how="all").reset_index())
    summary["customer_share_pct"] = 100 * summary.customers / summary.customers.sum()
    summary["revenue_share_pct"] = 100 * summary.scored_revenue / summary.scored_revenue.sum()
    champ = summary.loc[summary.segment == "Champions"]
    hib = summary.loc[summary.segment == "Hibernating"]
    theme.kpi_grid([
        theme.kpi_card("Scored customers", theme.fmt_int(len(seg)), None,
                       "Net revenue > 0, known IDs, full history"),
        theme.kpi_card("Champions", theme.fmt_pct(
            champ.customer_share_pct.iloc[0] if len(champ) else None), None,
            f"{theme.fmt_pct(champ.revenue_share_pct.iloc[0] if len(champ) else None)} of "
            "scored revenue"),
        theme.kpi_card("Hibernating", theme.fmt_pct(
            hib.customer_share_pct.iloc[0] if len(hib) else None), None,
            f"{theme.fmt_pct(hib.revenue_share_pct.iloc[0] if len(hib) else None)} of "
            "scored revenue"),
        theme.kpi_card("Scored revenue", theme.fmt_short(seg.monetary.sum()), None,
                       "Shares are within the selection"),
    ])

    left, right = st.columns([3, 2], gap="small")
    with left, theme.card("rfm"):
        top_seg = summary.loc[summary.revenue_share_pct.idxmax()]
        theme.card_head(f"{top_seg.segment}: {top_seg.customer_share_pct:.0f}% of customers, "
                        f"{top_seg.revenue_share_pct:.0f}% of scored revenue", "RFM segments")
        st.plotly_chart(charts.segment_bars(summary), config=theme.fig_config(), theme=None)
    with right, theme.card("segtable"):
        theme.card_head("Segment sizes", "Customers and share of scored revenue")
        theme.table(
            ["Segment", "Customers", "% customers", "% revenue"],
            [[r.segment, f"{int(r.customers):,}", f"{r.customer_share_pct:.1f}%",
              f"{r.revenue_share_pct:.1f}%"] for r in summary.itertuples()],
            numeric={1, 2, 3})
        with st.expander("How segments are assigned"):
            for name, rule in SEGMENT_RULES.items():
                st.markdown(f"**{name}**: {rule}")
            st.caption("R, F are quintile scores (5 = best): recency, frequency. Ties are broken "
                       "by customer ID, so the split is reproducible.")

    theme.section("Segment detail")
    pick = st.selectbox("Segment", [s for s in SEGMENT_ORDER if s in set(summary.segment)],
                        key="segment_pick")
    if pick:
        part = seg[seg.segment == pick]
        srow = summary[summary.segment == pick].iloc[0]
        theme.kpi_grid([
            theme.kpi_card("Customers", theme.fmt_int(srow.customers), None,
                           f"{theme.fmt_pct(srow.customer_share_pct)} of selection"),
            theme.kpi_card("Share of scored revenue", theme.fmt_pct(srow.revenue_share_pct),
                           None, f"Revenue {theme.fmt_short(srow.scored_revenue)}"),
            theme.kpi_card("Average recency", f"{srow.avg_recency:.0f} days", None,
                           "Days since last purchase"),
            theme.kpi_card("Average orders", f"{srow.avg_frequency:.1f}", None,
                           f"Average monetary {theme.fmt_money(srow.avg_monetary, 0)}"),
        ])
        top = part.sort_values("monetary", ascending=False).head(10)
        with theme.card("segtop"):
            theme.card_head(f"Top {len(top)} of {len(part):,} customers in {pick}",
                            "Ranked by net revenue, full history")
            theme.table(
                ["Customer ID", "Main country", "Recency (days)", "Orders", "Net revenue",
                 "R F M"],
                [[str(int(r.customer_id)), r.main_country, f"{int(r.recency_days):,}",
                  f"{int(r.frequency):,}", f"{r.monetary:,.2f}",
                  f"{int(r.r_score)} {int(r.f_score)} {int(r.m_score)}"]
                 for r in top.itertuples()],
                numeric={2, 3, 4, 5})

theme.section("Cohort retention")
coh = data.cohorts(f.keys)
if coh.empty:
    st.info("No known customers with a main country in this selection.")
else:
    sizes = coh.groupby("cohort_month").cohort_size.first()
    pivot = coh[coh.months_since_first.between(1, 12)].pivot(
        index="cohort_month", columns="months_since_first", values="retention_pct")
    pivot = pivot.reindex(sizes.index)  # keep a cohort that has no later month yet
    hi = data.bounds()[1]
    month1 = metrics.month1_retention(coh, hi)
    empty = [f"{pd.Timestamp(m):%b %Y}" for m in pivot.index[pivot.isna().all(axis=1)]]
    pivot.index = [f"{m}{'†' if m == '2009-12' else ''} ({int(sizes[m]):,})"
                   for m in pivot.index]
    with theme.card("cohort"):
        weighted = month1["rate"]
        theme.card_head(f"{theme.fmt_pct(weighted)} of a cohort buys again one month later"
                        if weighted is not None else "Too little history for month 1",
                        "Rows: month of first purchase (cohort size). Cells: % of the cohort "
                        "buying again N months later.")
        if len(pivot):
            st.plotly_chart(charts.cohort_heatmap(pivot), config=theme.fig_config(), theme=None)
        theme.footnote("† Dec 2009 includes customers who already existed before the data starts "
                       "on 1 Dec 2009. M0 is 100% by definition. Latest cohorts have little "
                       "history. The month-1 figure is weighted by cohort size and counts a "
                       "cohort only if it has a month-1 row. " + metrics.month1_note(month1, hi)
                       + (f" No later month is in the data for {', '.join(empty)}, so that row "
                          "is empty." if empty else ""))

theme.footnote("RFM and cohorts always use the full history; the date filter does not apply "
               "here. 22% of lines have no Customer ID, so these customers are not in any figure "
               "on this page. The country filter selects customers by main country (where they "
               "spent most) and never rescores them.")
