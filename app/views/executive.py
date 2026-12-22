"""Page 1: executive overview. Driven by the period and country filters."""

from __future__ import annotations

import streamlit as st

from core import charts, data, metrics, theme
from core import countries as iso
from core.filters import page_setup

f = page_setup("both", "executive")
lo = data.bounds()[0]
theme.page_header("Executive overview", "Performance at a glance",
                  "How the shop did in the selected dates, against the same dates a year earlier.",
                  (f.window_label, f.country_label, "Returns included in net revenue"))

cur = metrics.kpis(f.start, f.end, f.keys)
if not cur["lines"]:
    st.info("No sales match these filters. Widen the period or clear the country selection.")
    st.stop()

prior = metrics.prior_window(f.start, f.end, lo)
prev = metrics.kpis(*prior, f.keys) if prior else None
d = metrics.deltas(cur, prev)
hi = data.bounds()[1]
month1 = metrics.month1_retention(data.cohorts(()), hi)

shown = metrics.growth_table(data.monthly(f.keys), f.end, f.keys, f.start)
complete = shown[~shown.is_partial.astype(bool)]


def spark(series, what: str) -> str:
    return theme.sparkline(series, label=f"{what}, full months in the selection")


orders = complete.orders.where(complete.orders > 0)
fmt_d = theme.fmt_delta
theme.kpi_grid([
    theme.kpi_card("Net revenue", theme.fmt_short(cur["net_revenue"]),
                   fmt_d(d["net_revenue"].value, "pct"),
                   f"Gross {theme.fmt_short(cur['gross_sales'])} · returns "
                   f"{theme.fmt_short(cur['returns_value'])}",
                   spark(complete.net_revenue, "Monthly net revenue")),
    theme.kpi_card("Orders", theme.fmt_int(cur["orders"]),
                   fmt_d(d["orders"].value, "pct"), "Excludes cancellation invoices",
                   spark(complete.orders, "Monthly orders")),
    theme.kpi_card("Average order value", theme.fmt_money(cur["aov"]),
                   fmt_d(d["aov"].value, "pct"), "Net revenue / orders",
                   spark(complete.net_revenue / orders, "Monthly average order value")),
    theme.kpi_card("Items per order",
                   "–" if cur["items_per_order"] is None else f"{cur['items_per_order']:,.1f}",
                   fmt_d(d["items_per_order"].value, "pct"), "Units on sales lines / orders",
                   spark(complete.units_sold / orders, "Monthly items per order")),
    theme.kpi_card("Return rate", theme.fmt_pct(cur["return_rate_pct"]),
                   fmt_d(d["return_rate_pct"].value, "pp", invert=True), "Returns / gross sales",
                   spark(100 * complete.returns_value
                         / complete.gross_sales.where(complete.gross_sales > 0),
                         "Monthly return rate")),
    theme.kpi_card("Repeat-customer rate", theme.fmt_pct(cur["repeat_rate_pct"]),
                   fmt_d(d["repeat_rate_pct"].value, "pp"),
                   f"{cur['repeat_customers']:,} of {cur['buyers_with_order']:,} known buyers"),
    theme.kpi_card("Top-10 product share", theme.fmt_pct(cur["top10_share_pct"]),
                   fmt_d(d["top10_share_pct"].value, "pp", neutral=True),
                   f"Pareto: {cur['pareto_products']:,} of {cur['positive_products']:,} "
                   "products make 80%"),
    theme.kpi_card("Month-1 retention", theme.fmt_pct(month1["rate"]), None,
                   "Full history, not filtered. " + metrics.month1_note(month1, hi)),
])

countries = data.countries(f.start, f.end, f.keys)
prods = data.products(f.start, f.end, f.keys)
pos = prods[prods.net_revenue > 0]

left, right = st.columns([2, 1], gap="small")
with left, theme.card("trend"):
    both = shown.dropna(subset=["prior_net"])
    if len(both):
        above = int((both.net_revenue > both.prior_net).sum())
        finding = f"Revenue beat the prior year in {above} of {len(both)} comparable months"
    elif len(complete):
        row = complete.loc[complete.net_revenue.idxmax()]
        finding = (f"{row.month_start:%b %Y} was the strongest full month: "
                   f"{theme.fmt_short(row.net_revenue)}")
    else:
        finding = "Monthly net revenue"
    theme.card_head(finding, "Net revenue by month, selected days only")
    if len(shown):
        st.plotly_chart(charts.monthly_columns(shown, height=380), config=theme.fig_config(),
                        theme=None)
        note = metrics.partial_note(shown)
        if note:
            theme.footnote(note)
    else:
        st.info("No months to show.")
    theme.page_link("views/sales.py", "Sales trends")

with right, theme.card("takeaways"):
    theme.card_head("Key takeaways", "Built from the numbers on this page")
    peak = None
    if len(complete):
        row = complete.loc[complete.net_revenue.idxmax()]
        peak = (f"{row.month_start:%b %Y}", float(row.net_revenue))
    top_c = None
    if len(countries):
        top_c = (countries.country.iloc[0], float(countries.net_revenue_share_pct.iloc[0]))
    top_p = None
    if len(pos):
        top_p = (pos.description.iloc[0], float(100 * pos.net_revenue.iloc[0] / cur[
            "net_revenue"]) if cur["net_revenue"] else 0.0)
    items = "".join(f"<li>{theme.escape(line)}</li>" for line in metrics.takeaways(
        cur, d, peak, top_c, top_p, f.window_label))
    theme.html(f'<ul class="takeaways">{items}</ul>')

a, b, c = st.columns(3, gap="small")
with a, theme.card("markets"):
    abroad = countries[countries.country != iso.UK_NAME].head(5)
    uk = countries[countries.country == iso.UK_NAME]
    if len(uk) and len(abroad):
        finding = (f"UK is {uk.net_revenue_share_pct.iloc[0]:.0f}% of revenue; "
                   f"{abroad.country.iloc[0]} leads abroad")
        what, rows = "Top markets outside the UK, net revenue", abroad
    else:
        rows = countries.head(5)
        finding = f"{rows.country.iloc[0]} is the largest market"
        what = "Top markets, net revenue"
    theme.card_head(finding, what)
    theme.bar_list([(r.country, theme.fmt_short(r.net_revenue), r.net_revenue)
                    for r in rows.itertuples()])
    theme.page_link("views/countries.py", "Countries")
with b, theme.card("products"):
    top5 = pos.head(5)
    if len(top5):
        share = 100 * top5.net_revenue.sum() / pos.net_revenue.sum()
        theme.card_head(f"Five products bring {share:.1f}% of revenue",
                        "Top products, net revenue")
        theme.bar_list([(r.description, theme.fmt_short(r.net_revenue), r.net_revenue)
                        for r in top5.itertuples()])
    else:
        theme.card_head("No product with positive net revenue")
    theme.page_link("views/products.py", "Products and returns")
with c, theme.card("segments"):
    seg = data.rfm()
    if f.countries:
        seg = seg[seg.main_country.isin(f.countries)]
    if len(seg):
        money = seg.groupby("segment").monetary.sum().sort_values(ascending=False)
        share = 100 * money / money.sum()
        theme.card_head(f"{share.index[0]} hold {share.iloc[0]:.0f}% of scored revenue",
                        "RFM segment mix, full history (not date filtered)")
        theme.bar_list([(name, f"{v:.1f}%", v) for name, v in share.head(5).items()])
    else:
        theme.card_head("No scored customers in this selection")
    theme.page_link("views/customers.py", "Customers")

theme.footnote("Deltas compare the selected dates with the same dates one year earlier; they are "
               "blank when that earlier window is not fully inside the data. Sparklines show full "
               "months only. Customer metrics use known Customer IDs (22% of lines have none). "
               "No currency symbol: the source does not state the currency.")
