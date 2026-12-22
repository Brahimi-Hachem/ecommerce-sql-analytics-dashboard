"""Page 2: sales trends. Month view with MoM and YoY, and a weekday by hour heatmap."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core import charts, data, metrics, theme
from core.filters import page_setup

f = page_setup("both", "sales")
theme.page_header("Sales trends", "Revenue over time",
                  "Month by month, and when in the week customers buy.",
                  (f.window_label, f.country_label))

if not data.totals(f.start, f.end, f.keys)["lines"]:
    st.info("No sales match these filters. Widen the period or clear the country selection.")
    st.stop()

shown = metrics.growth_table(data.monthly(f.keys), f.end, f.keys, f.start)
complete = shown[~shown.is_partial.astype(bool)]
note = metrics.partial_note(shown)


def pct(v) -> str:
    return "–" if pd.isna(v) else f"{v:+.1f}%"


if len(complete):
    best = complete.loc[complete.net_revenue.idxmax()]
    worst = complete.loc[complete.net_revenue.idxmin()]
    theme.kpi_grid([
        theme.kpi_card("Best full month", theme.fmt_short(best.net_revenue), None,
                       f"{best.month_start:%b %Y}"),
        theme.kpi_card("Weakest full month", theme.fmt_short(worst.net_revenue), None,
                       f"{worst.month_start:%b %Y}"),
        theme.kpi_card("Average full month", theme.fmt_short(complete.net_revenue.mean()), None,
                       f"Over {len(complete)} full months"),
        theme.kpi_card("Best month vs average",
                       f"{best.net_revenue / complete.net_revenue.mean():.1f}x"
                       if complete.net_revenue.mean() > 0 else "–", None, "Peak vs average month"),
    ])

with theme.card("monthly"):
    if len(complete):
        best = complete.loc[complete.net_revenue.idxmax()]
        theme.card_head(f"Revenue peaked in {best.month_start:%B %Y} at "
                        f"{theme.fmt_short(best.net_revenue)} (full months)",
                        "Monthly net revenue, selected days only")
    else:
        theme.card_head("No full month inside these dates", "Monthly net revenue")
    if len(shown):
        st.plotly_chart(charts.monthly_columns(shown), config=theme.fig_config(), theme=None)
        if note:
            theme.footnote(note)

with theme.card("table"):
    yoy = shown.dropna(subset=["yoy_pct"])
    up = int((yoy.yoy_pct > 0).sum())
    theme.card_head(f"{up} of {len(yoy)} comparable months grew year on year"
                    if len(yoy) else "No prior-year data to compare", "Month by month")
    theme.table(
        ["Month", "Net revenue", "Orders", "MoM", "YoY", "YoY basis"],
        [[label, theme.fmt_money(r.net_revenue), theme.fmt_int(r.orders), pct(r.mom_pct),
          pct(r.yoy_pct), r.yoy_basis]
         for label, r in zip(metrics.month_labels(shown), shown.itertuples(), strict=True)],
        numeric={1, 2, 3, 4}, max_height=520)
    theme.footnote((note + " " if note else "")
                   + "A partial month has no MoM, nor does the month after one cut by the start "
                     "date. Its YoY compares the same days of both years.")

with theme.card("heatmap"):
    head = st.empty()
    metric = st.segmented_control("Measure", ["Orders", "Net revenue"], default="Orders",
                                  key="hm_metric") or "Orders"
    hm = data.weekday_hour(f.start, f.end, f.keys)
    if len(hm) and hm.orders.sum() > 0:
        col = "orders" if metric == "Orders" else "net_revenue"
        top = hm.loc[hm[col].idxmax()]
        with head.container():
            theme.card_head(
                f"{charts.DAYS[int(top.isodow) - 1]} {int(top.hour):02d}:00 is the busiest hour "
                f"by {metric.lower()}", "Weekday and hour, invoice timestamps in the file")
        st.plotly_chart(charts.weekday_hour_heatmap(hm, col, metric), config=theme.fig_config(),
                        theme=None)
        theme.footnote("Darker means more. Hours and weekdays with no sales are left out.")
    else:
        st.info("No orders match these filters for the heatmap.")
