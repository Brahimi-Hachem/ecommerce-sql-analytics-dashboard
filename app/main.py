"""Entry point: streamlit run app/main.py. Pages live in app/views/."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"

st.set_page_config(
    page_title="Online retail analytics",
    page_icon=str(ASSETS / "mark.svg"),
    layout="wide",
    initial_sidebar_state=256,
)
st.logo(str(ASSETS / "logo.svg"), size="large", icon_image=str(ASSETS / "mark.svg"))

PAGES = [
    st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
    st.Page("views/executive.py", title="Executive overview", icon=":material/dashboard:"),
    st.Page("views/sales.py", title="Sales trends", icon=":material/trending_up:"),
    st.Page("views/products.py", title="Products and returns", icon=":material/inventory_2:"),
    st.Page("views/customers.py", title="Customers", icon=":material/group:"),
    st.Page("views/countries.py", title="Countries", icon=":material/public:"),
    st.Page("views/quality.py", title="Data quality", icon=":material/fact_check:"),
]

st.navigation(PAGES, expanded=True).run()
