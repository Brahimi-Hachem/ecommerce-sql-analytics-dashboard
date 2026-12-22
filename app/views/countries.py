"""Page 5: countries. World map, ranking and a single-country profile."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core import charts, data, metrics, theme
from core import countries as iso
from core.filters import page_setup

f = page_setup("both", "countries")
theme.page_header("Countries", "Where revenue comes from",
                  "Map, ranking and a profile for any market.",
                  (f.window_label, f.country_label))

ct = data.countries(f.start, f.end, f.keys)
if ct.empty:
    st.info("No sales match these filters. Widen the period or clear the country selection.")
    st.stop()

ct = ct.assign(iso3=ct.country.map(iso.to_iso3))
uk = ct[ct.country == iso.UK_NAME]
abroad = ct[ct.country != iso.UK_NAME]
total_net = float(ct.net_revenue.sum())
uk_share = (100 * uk.net_revenue.iloc[0] / total_net) if len(uk) and total_net else None

theme.kpi_grid([
    theme.kpi_card("UK share of net revenue", theme.fmt_pct(uk_share), None,
                   f"{theme.fmt_short(uk.net_revenue.iloc[0])} of {theme.fmt_short(total_net)}"
                   if len(uk) else "The United Kingdom is not in the selection"),
    theme.kpi_card("Net revenue outside UK", theme.fmt_short(abroad.net_revenue.sum()), None,
                   "All other entries in the selection"),
    theme.kpi_card("Entries outside UK", theme.fmt_int(len(abroad)), None,
                   "Countries and regions with sales lines"),
    theme.kpi_card("Largest market abroad",
                   abroad.country.iloc[0] if len(abroad) else "–", None,
                   theme.fmt_short(abroad.net_revenue.iloc[0]) if len(abroad) else None),
])

exclude_uk = st.toggle("Exclude UK from map and ranking", value=True, key="exclude_uk",
                       help="The UK is most of the revenue and flattens every other bar. It "
                            "stays in the share card and the country table.")
ranked = abroad if exclude_uk else ct
suffix = " outside the UK" if exclude_uk and len(uk) else ""

with theme.card("map"):
    mapped = ct[ct.iso3.notna()]
    map_df = mapped[mapped.iso3 != iso.UK_ISO3] if exclude_uk else mapped
    named = ranked[ranked.iso3.notna()]
    theme.card_head(f"{named.country.iloc[0]} is the largest mapped market{suffix}"
                    if len(named) else "No mapped country to colour", "Net revenue by country")
    view = st.segmented_control("Map view", ["World", "Europe"], default="World",
                                key="map_view") or "World"
    if len(map_df):
        swatches = "".join(f'<span><i style="background:{c}"></i>{label}</span>'
                           for c, label in zip(theme.BINS, charts.BIN_LABELS, strict=True))
        theme.html(f'<div class="legend">{swatches}<span><i style="background:{theme.NO_DATA}">'
                   "</i>no sales or not shown</span></div>")
        st.plotly_chart(charts.choropleth(map_df, europe=view == "Europe"),
                        config=theme.fig_config(), theme=None)
    else:
        st.info("No mapped country is left to colour after excluding the UK.")
    unmapped = ct[ct.iso3.isna()]
    if len(unmapped):
        listed = "; ".join(f"{r.country} {r.net_revenue:,.0f} ({r.net_revenue_share_pct:.2f}%)"
                           for r in unmapped.itertuples())
        theme.footnote(f"Not on the map (not a single country): {listed}.")

with theme.card("rank"):
    if len(ranked):
        share = 100 * ranked.net_revenue.head(5).sum() / ranked.net_revenue.sum()
        theme.card_head(f"The top five{suffix} make {share:.0f}% of that revenue"
                        if len(ranked) > 5 else f"{ranked.country.iloc[0]} leads the selection",
                        f"Top 15 countries{suffix}, net revenue")
        st.plotly_chart(charts.country_bar(ranked, 15), config=theme.fig_config(), theme=None)
    else:
        st.info("Only the UK is selected. Switch off the UK toggle to rank it.")


def num(v, fmt: str) -> str:
    return "–" if pd.isna(v) else fmt.format(v)


with theme.card("countrytable"):
    small = int((ct.known_customers < 10).sum())
    theme.card_head(f"{small} of {len(ct)} entries have fewer than 10 known customers",
                    "Country table. Customers = known IDs. For entries marked † the "
                    "per-customer figure is not meaningful.")
    theme.table(
        ["Country", "Net revenue", "Share", "Orders", "AOV", "Return rate", "Customers",
         "Per customer"],
        [[r.country + (" †" if r.known_customers < 10 else ""), f"{r.net_revenue:,.0f}",
          f"{r.net_revenue_share_pct:.2f}%", f"{r.orders:,}", num(r.aov, "{:,.2f}"),
          num(r.return_rate_pct, "{:.2f}%"), f"{r.known_customers:,}",
          num(r.revenue_per_known_customer, "{:,.0f}")] for r in ct.itertuples()],
        numeric=set(range(1, 8)), max_height=520)

theme.section("Country profile")
names = list(ct.country)
pick = st.selectbox("Country", names, key="country_pick")
pk = (int(ct.loc[ct.country == pick, "country_key"].iloc[0]),)
ck = metrics.kpis(f.start, f.end, pk)
theme.kpi_grid([
    theme.kpi_card("Net revenue", theme.fmt_short(ck["net_revenue"]), None,
                   f"Share {theme.fmt_pct(100 * ck['net_revenue'] / total_net)}"
                   if total_net else None),
    theme.kpi_card("Orders", theme.fmt_int(ck["orders"]), None,
                   f"AOV {theme.fmt_money(ck['aov'])}"),
    theme.kpi_card("Return rate", theme.fmt_pct(ck["return_rate_pct"]), None,
                   f"Returns {theme.fmt_short(ck['returns_value'])}"),
    theme.kpi_card("Known customers", theme.fmt_int(ck["known_buyers"]), None,
                   "Lines without a Customer ID are not counted"),
])
mon = metrics.growth_table(data.monthly(pk), f.end, pk, f.start)
left, right = st.columns([3, 2], gap="small")
with left, theme.card("profiletrend"):
    full = mon[~mon.is_partial.astype(bool)]
    if len(full):
        best = full.loc[full.net_revenue.idxmax()]
        theme.card_head(f"{pick}: best full month was {best.month_start:%b %Y}",
                        "Monthly net revenue")
    else:
        theme.card_head(f"{pick}: monthly net revenue")
    if len(mon):
        st.plotly_chart(charts.monthly_columns(mon, compare=False), config=theme.fig_config(),
                        theme=None)
        if metrics.partial_note(mon):
            theme.footnote(metrics.partial_note(mon))
    else:
        st.info("No months to show.")
with right, theme.card("profileproducts"):
    top = data.products(f.start, f.end, pk).query("net_revenue > 0").head(5)
    if len(top):
        theme.card_head(f"Leading product: {top.description.iloc[0]}", "Top 5 products")
        theme.bar_list([(r.description, f"{r.net_revenue:,.0f}", r.net_revenue)
                        for r in top.itertuples()])
    else:
        st.info("No product with positive net revenue here.")
