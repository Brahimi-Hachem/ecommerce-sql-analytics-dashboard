"""Landing page: what the dashboard covers and one card per page, each with a live number.

The page shows no filter widgets; its numbers use the filters already chosen, so a card
shows the same figure as the page it opens.
"""

from __future__ import annotations

from html import escape

import streamlit as st

from core import countries as iso
from core import data, metrics, theme
from core.filters import page_setup

ICONS = {
    "overview": '<path d="M4 4h7v7H4zM13 4h7v4h-7zM13 11h7v9h-7zM4 13h7v7H4z"/>',
    "sales": '<path d="M3 17l6-6 4 4 8-8M15 7h6v6"/>',
    "products": '<path d="M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10"/>',
    "customers": '<path d="M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M17 4a4 4 0 0 1 '
                 '0 7M18 14a7 7 0 0 1 4 7"/>',
    "countries": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3'
                 'c-3 3-3 15 0 18"/>',
    "quality": '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM8 12l3 3 5-6"/>',
}

f = page_setup("none", "home")
lo, hi = data.bounds()
theme.page_header(
    "Home", "Online retail analytics",
    "Sales, products, customers and countries of one UK-based online retailer, from its "
    "transaction lines. Choose a page below.",
    (f"Data: {lo:%d %b %Y} to {hi:%d %b %Y}", "Source: UCI Online Retail II, CC BY 4.0"))

selection = f"{f.window_label} · {f.country_label}"
full_history = f"Full history · {f.country_label}"
cur = metrics.kpis(f.start, f.end, f.keys)
nothing = "No sales in the current selection"

if cur["lines"]:
    months = metrics.growth_table(data.monthly(f.keys), f.end, f.keys, f.start)
    complete = months[~months.is_partial.astype(bool)]
    revenue = (theme.fmt_short(cur["net_revenue"]), f"net revenue · {selection}")
    if len(complete):
        best = complete.loc[complete.net_revenue.idxmax()]
        sales = (theme.fmt_short(best.net_revenue),
                 f"best full month, {best.month_start:%b %Y} · {selection}")
    else:
        sales = (theme.fmt_int(cur["orders"]), f"orders · {selection}")
    products = (theme.fmt_int(cur["pareto_products"]),
                f"products make 80% of revenue · {selection}")
    ct = data.countries(f.start, f.end, f.keys)
    uk = ct[ct.country == iso.UK_NAME]
    if len(uk):
        countries = (theme.fmt_pct(uk.net_revenue_share_pct.iloc[0]),
                     f"of net revenue is from the UK · {selection}")
    else:
        countries = (theme.fmt_short(ct.net_revenue.iloc[0]),
                     f"net revenue from {ct.country.iloc[0]}, the largest · {selection}")
else:
    revenue = sales = products = countries = ("–", f"{nothing} · {selection}")

seg = data.rfm()
if f.countries:
    seg = seg[seg.main_country.isin(f.countries)]
customers = (theme.fmt_int(len(seg)), f"scored customers · {full_history}")
quality = (theme.fmt_int(data.reconciliation_live()["fact_rows"]),
           "sales lines kept and reconciled · full file, no filters")

CARDS = [
    ("overview", "views/executive.py", "Executive overview",
     "Headline KPIs against the same dates a year earlier.", revenue),
    ("sales", "views/sales.py", "Sales trends",
     "Month by month, plus busiest weekdays and hours.", sales),
    ("products", "views/products.py", "Products and returns",
     "Top sellers, concentration, returns and any one product.", products),
    ("customers", "views/customers.py", "Customers",
     "RFM segments and monthly cohort retention.", customers),
    ("countries", "views/countries.py", "Countries",
     "World and Europe map, ranking and country profiles.", countries),
    ("quality", "views/quality.py", "Data quality",
     "Cleaning, reconciliation and KPI definitions.", quality),
]

with st.container(key="homegrid"):
    for key, page, name, what, (number, context) in CARDS:
        with st.container(key=f"card_home_{key}"):
            theme.html(
                f'<div class="home-name"><svg viewBox="0 0 24 24" aria-hidden="true">'
                f'{ICONS[key]}</svg>{escape(name)}</div>'
                f'<div class="home-what">{escape(what)}</div>'
                f'<div class="home-num">{escape(number)}</div>'
                f'<div class="home-ctx">{escape(context)}</div>')
            theme.page_link(page, f"Open {name}")
