"""Sidebar filters shared by the pages.

Streamlit drops a widget's state when another page is opened (the widget ID includes the page),
so the chosen values are kept in a plain session_state entry, STORE. Widgets are filled from it
when a page is entered, and write back to it from on_change. A date range is stored only once
both dates are picked. Pages read the stored values, including pages that show no widgets.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import streamlit as st

from core import data, theme
from core.metrics import shift_year

PRESETS = ("Last 12 months", "Full history", "Custom dates")


@dataclass(frozen=True)
class Filters:
    start: dt.date
    end: dt.date
    countries: tuple[str, ...]  # empty = all countries
    keys: tuple[int, ...]  # country_key values for the SQL filter (empty = all)
    preset: str

    @property
    def window_label(self) -> str:
        return f"{self.start:%d %b %Y} to {self.end:%d %b %Y}"

    @property
    def country_label(self) -> str:
        if not self.countries:
            return "all countries"
        if len(self.countries) <= 3:
            return ", ".join(self.countries)
        return f"{len(self.countries)} countries"


def last_12_months(hi: dt.date) -> dt.date:
    """First day of the 12 months that end on hi (9 Dec 2011 gives 10 Dec 2010)."""
    return shift_year(hi) + dt.timedelta(days=1)


STORE = "_filters"
LAST_PAGE = "_filters_page"


def _complete(value) -> bool:
    return isinstance(value, (tuple, list)) and len(value) == 2


def _save(name: str) -> None:
    value = st.session_state[name]
    if name != "f_custom" or _complete(value):
        st.session_state[STORE][name] = value


def _stored(name: str, default):
    store = st.session_state.setdefault(STORE, {})
    if name not in store:
        value = st.session_state.get(name, default)
        store[name] = value if name != "f_custom" or _complete(value) else default
    return store[name]


def _fill(name: str, value, entered: bool) -> None:
    """Put the stored value in the widget on entering a page or when the widget is new. On
    later reruns the widget is left alone, so a half-picked date range is not overwritten."""
    if entered or name not in st.session_state:
        st.session_state[name] = value


def page_setup(mode: str, page: str) -> Filters:
    """Inject the theme and render the sidebar. mode: both | country | none."""
    theme.inject_css()
    theme.register_plotly_template()
    lo, hi = data.bounds()
    names = tuple(data.country_lookup().country)
    default_range = (last_12_months(hi), hi)
    entered = st.session_state.get(LAST_PAGE) != page
    st.session_state[LAST_PAGE] = page
    preset = _stored("f_preset", PRESETS[0])
    custom = tuple(_stored("f_custom", default_range))
    countries = tuple(_stored("f_countries", []))

    with st.sidebar:
        if mode == "both":
            _fill("f_preset", preset, entered)
            st.selectbox("Period", PRESETS, key="f_preset", on_change=_save, args=("f_preset",))
            if preset == "Custom dates":
                _fill("f_custom", custom, entered)
                st.date_input("Dates", value=default_range, min_value=lo, max_value=hi,
                              format="DD/MM/YYYY", key="f_custom", on_change=_save,
                              args=("f_custom",))
            theme.html(f'<div class="side-note">Data ends {hi:%d %b %Y}; Dec 2011 is '
                       "partial.</div>")
        if mode in ("both", "country"):
            _fill("f_countries", list(countries), entered)
            st.multiselect(
                "Countries", options=names, key="f_countries", placeholder="All countries",
                on_change=_save, args=("f_countries",),
                help="Empty means all countries. On Customers this selects customers by "
                     "main country and never rescores them.",
            )
        if mode != "none":
            st.divider()
        theme.html('<div class="side-note">Source: UCI Online Retail II, CC BY 4.0. Values are '
                   "in the source currency, which the file does not state.</div>")

    start, end = {"Last 12 months": default_range, "Full history": (lo, hi),
                  "Custom dates": custom}[preset]
    if start > end:
        start, end = end, start
    return Filters(start=start, end=end, countries=countries,
                   keys=data.country_keys(countries), preset=preset)
