"""Page 3: products and returns, then a single-product detail view."""

from __future__ import annotations

import streamlit as st

from core import charts, data, metrics, theme
from core.filters import page_setup

f = page_setup("both", "products")
theme.page_header("Products and returns", "What sells and what comes back",
                  "Revenue concentration, returns, and a profile for any product.",
                  (f.window_label, f.country_label))

prod = data.products(f.start, f.end, f.keys)
cur = metrics.kpis(f.start, f.end, f.keys)
if not cur["lines"] or prod.empty:
    st.info("No sales match these filters. Widen the period or clear the country selection.")
    st.stop()

pos = prod[prod.net_revenue > 0].reset_index(drop=True)

theme.kpi_grid([
    theme.kpi_card("Products with net revenue", theme.fmt_int(cur["positive_products"]),
                   None, f"{len(prod):,} product codes sold in the selection"),
    theme.kpi_card("Top-10 product share", theme.fmt_pct(cur["top10_share_pct"]),
                   None, "Share of positive product net revenue"),
    theme.kpi_card("Products making 80%", theme.fmt_int(cur["pareto_products"]),
                   None, theme.fmt_pct(cur["pareto_product_pct"]) + " of products"),
    theme.kpi_card("Return rate", theme.fmt_pct(cur["return_rate_pct"]), None,
                   f"Returns {theme.fmt_short(cur['returns_value'])} of gross "
                   f"{theme.fmt_short(cur['gross_sales'])}"),
])

left, right = st.columns([3, 2], gap="small")
with left, theme.card("top"):
    if len(pos):
        theme.card_head(f"{pos.description.iloc[0]} is the top seller at "
                        f"{theme.fmt_short(pos.net_revenue.iloc[0])}",
                        "Top 15 products by net revenue")
        st.plotly_chart(charts.top_products_bar(pos, 15), config=theme.fig_config(), theme=None)
    else:
        theme.card_head("No product with positive net revenue")
with right, theme.card("pareto"):
    theme.card_head(f"{theme.fmt_pct(cur['pareto_product_pct'])} of products make 80% of revenue",
                    "Pareto curve; the orange line marks that share")
    st.plotly_chart(charts.pareto_curve(pos, cur["pareto_product_pct"], height=450),
                    config=theme.fig_config(), theme=None)

left, right = st.columns(2, gap="small")
with left, theme.card("returns"):
    worst = prod.sort_values("returns_value", ascending=False).iloc[0]
    if worst.returns_value > 0:
        theme.card_head(f"{worst.description} has the most returned value: "
                        f"{theme.fmt_short(worst.returns_value)}",
                        "Ten products with the largest returned value")
        st.plotly_chart(charts.returns_bar(prod, 10), config=theme.fig_config(), theme=None)
    else:
        theme.card_head("No returns in this selection")
with right, theme.card("rate"):
    top_rr = (prod[(prod.gross_sales >= 500) & (prod.returns_value > 0)]
              .sort_values("return_rate_pct", ascending=False).head(10))
    if len(top_rr):
        theme.card_head(f"Highest return rate: {top_rr.return_rate_pct.iloc[0]:.1f}% on "
                        f"{top_rr.description.iloc[0]}",
                        "Products with at least 500 in gross sales")
        theme.table(
            ["Product", "Returns", "Rate"],
            [[f"{r.description} ({r.stock_code})", theme.fmt_money(r.returns_value),
              theme.fmt_pct(r.return_rate_pct)] for r in top_rr.itertuples()],
            numeric={1, 2})
        theme.footnote("A rate can exceed 100% when returns in the selected dates relate to "
                       "sales made before them.")
    else:
        theme.card_head("No returns among products with at least 500 in gross sales")

theme.section("Single product")
options = prod.head(500)
labels = {int(r.product_key): f"{r.description} ({r.stock_code})" for r in options.itertuples()}
choice = st.selectbox("Product (500 largest by net revenue)", list(labels),
                      format_func=lambda k: labels[k], key="product_pick")
row = prod[prod.product_key == choice].iloc[0]
share = 100 * row.net_revenue / cur["net_revenue"] if cur["net_revenue"] else None
theme.kpi_grid([
    theme.kpi_card("Net revenue", theme.fmt_money(row.net_revenue),
                   None, f"Share of selection {theme.fmt_pct(share)}"),
    theme.kpi_card("Units sold", theme.fmt_int(row.units_sold), None,
                   f"Orders {theme.fmt_int(row.orders)}"),
    theme.kpi_card("Return rate", theme.fmt_pct(row.return_rate_pct), None,
                   f"Returns {theme.fmt_money(row.returns_value)}"),
    theme.kpi_card("Revenue rank", f"#{int(row.revenue_rank):,}", None,
                   f"Pareto class {row.pareto_class or '–'}"),
])
with theme.card("product"):
    pm = data.product_monthly(int(choice), f.start, f.end, f.keys)
    if len(pm):
        pm["month_start"] = [m.date() for m in pm.month_start]
        # A month is partial when the selected dates or the end of the data cut it.
        pm["is_partial"] = [m < f.start or metrics.month_end(m) > f.end for m in pm.month_start]
        best = pm.loc[pm.net_revenue.idxmax()]
        theme.card_head(f"Best month for this product: {best.month_start:%b %Y} "
                        f"({theme.fmt_short(best.net_revenue)})",
                        "Monthly net revenue; hollow points (*) are partial months")
        st.plotly_chart(charts.line_trend(pm), config=theme.fig_config(), theme=None)
    else:
        st.info("This product has no lines in the selected dates.")
