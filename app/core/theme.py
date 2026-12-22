"""Palette, CSS and Plotly template, plus number formats."""

from __future__ import annotations

import math
from html import escape

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

NAVY = "#1F4E79"
ORANGE = "#E69F00"
LIGHT_BLUE = "#56B4E9"
GREEN = "#009E73"
VERMILLION = "#D55E00"
PINK = "#CC79A7"
GREY = "#6B7280"
BG = "#F3F5F8"
CARD = "#FFFFFF"
BORDER = "#E2E6EB"
TEXT_STRONG = "#1F2937"
TEXT_SECONDARY = "#4B5563"
POSITIVE = "#1B7F5C"
NEGATIVE = "#C0392B"
HEAT = ["#F4F7FB", "#DCE6F0", "#1F4E79"]
NAVY_DEEP = "#102A43"
NO_DATA = "#DADDE2"
# Map bins, light to dark. Every step stays blue so that "no sales" (grey) reads differently.
BINS = ["#C9E4F7", "#9CCBEE", "#6AAEDF", "#3F8BC6", "#2A69A3", "#1F4E79", "#0B2038"]
CATEGORICAL = [NAVY, ORANGE, LIGHT_BLUE, GREEN, VERMILLION, PINK, GREY, "#0072B2"]
FONT = "Segoe UI, system-ui, -apple-system, Helvetica, Arial, sans-serif"

CSS = f"""
<style>
html, body, .stApp {{ font-family: {FONT}; color: {TEXT_STRONG}; }}
.stApp {{ background: {BG}; }}
#MainMenu, footer, [data-testid="stAppDeployButton"], [data-testid="stStatusWidget"] {{
  display: none !important; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding: 1.4rem 2rem 2rem 2rem; max-width: 1360px; }}
[data-testid="stSidebarNav"] a {{ border-radius: 8px; padding-top: 0.3rem;
  padding-bottom: 0.3rem; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: #24496B;
  box-shadow: inset 3px 0 0 {ORANGE}; }}
/* Streamlit pulls markdown blocks up by 1rem, which overlaps custom HTML. */
[data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
[data-testid="stSidebar"] [data-testid="stDateInputField"],
[data-testid="stSidebar"] [data-testid="stDateInputField"] * {{ font-size: 0.78rem; }}
/* The date picker opens outside the sidebar with its navy surface but the page's dark text. */
[data-testid="stDateInputCalendar"] table, [data-testid="stDateInputCalendar"] table * {{
  color: #F0F4F8; }}
.side-note {{ color: #B6CBE0; font-size: 0.76rem; line-height: 1.45; }}

/* Page header band */
.st-key-hero {{ background: {NAVY_DEEP}; border-radius: 14px; padding: 1.15rem 1.4rem 1.1rem;
  border-bottom: 4px solid {ORANGE}; gap: 0.35rem; }}
.st-key-hero h1 {{ color: #FFFFFF !important; font-size: 1.75rem !important;
  font-weight: 700 !important; padding: 0 !important; line-height: 1.2; }}
.st-key-hero [data-testid="stHeaderActionElements"] {{ display: none; }}
.eyebrow {{ color: #8FD0F4; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em;
  text-transform: uppercase; }}
.lead {{ color: #D6E4F0; font-size: 0.93rem; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 0.55rem; }}
.chip {{ background: #1F4468; color: #FFFFFF; border-radius: 999px; padding: 2px 11px;
  font-size: 0.78rem; }}

/* Cards: one surface for text, charts and tables */
[class*="st-key-card"] {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px;
  padding: 1rem 1.1rem 0.9rem; box-shadow: 0 1px 3px rgba(16,42,67,0.06); gap: 0.6rem; }}
.card-title {{ font-size: 1.04rem; font-weight: 650; color: {TEXT_STRONG}; line-height: 1.35; }}
.card-sub {{ font-size: 0.8rem; color: {TEXT_SECONDARY}; margin-top: 2px; }}
.section {{ font-size: 0.78rem; font-weight: 700; letter-spacing: 0.1em; color: {NAVY};
  text-transform: uppercase; border-bottom: 2px solid {BORDER}; padding-bottom: 4px;
  margin-top: 0.6rem; }}

/* KPI cards */
.kpi-grid {{ display: grid; gap: 12px; grid-template-columns: repeat(4, minmax(0, 1fr)); }}
@media (max-width: 1100px) {{ .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 560px) {{ .kpi-grid {{ grid-template-columns: 1fr; }} }}
.kpi {{ background: {CARD}; border: 1px solid {BORDER}; border-top: 3px solid {NAVY};
  border-radius: 12px; padding: 0.75rem 0.95rem; min-width: 0; display: flex;
  flex-direction: column; box-shadow: 0 1px 3px rgba(16,42,67,0.06); }}
.kpi-label {{ color: {TEXT_SECONDARY}; font-size: 0.73rem; font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.05em; }}
.kpi-value {{ color: {NAVY}; font-size: 1.8rem; font-weight: 700; line-height: 1.2;
  overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }}
.kpi-value.small {{ font-size: 1.25rem; padding: 0.35rem 0; }}
.kpi-delta {{ font-size: 0.8rem; font-weight: 600; }}
.kpi-delta.up {{ color: {POSITIVE}; }}
.kpi-delta.down {{ color: {NEGATIVE}; }}
.kpi-delta.na {{ color: {TEXT_SECONDARY}; }}
.kpi-note {{ color: {TEXT_SECONDARY}; font-size: 0.74rem; margin-top: 0.2rem; }}
.spark {{ margin-top: auto; padding-top: 0.45rem; }}
.spark svg {{ display: block; width: 100%; height: 30px; }}

/* Tables */
.tbl-wrap {{ overflow: auto; }}
table.tbl {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; margin: 0;
  font-variant-numeric: tabular-nums; }}
table.tbl th, table.tbl td {{ border: 0; border-bottom: 1px solid {BORDER};
  padding: 0.38rem 0.45rem; text-align: left; vertical-align: top; }}
table.tbl th {{ color: {TEXT_SECONDARY}; font-size: 0.74rem; font-weight: 600; position: sticky;
  top: 0; background: {CARD}; vertical-align: bottom; }}
table.tbl th.num, table.tbl td.num {{ text-align: right; }}
table.tbl td.num {{ white-space: nowrap; }}
table.tbl tr:hover td {{ background: #F5F8FC; }}

/* Mini bar lists */
.bars {{ display: flex; flex-direction: column; gap: 9px; }}
.bar-row {{ display: flex; justify-content: space-between; gap: 8px; font-size: 0.82rem; }}
.bar-row b {{ white-space: nowrap; font-variant-numeric: tabular-nums; }}
.bar-track {{ height: 6px; background: #EAF0F6; border-radius: 4px; margin-top: 3px; }}
.bar-fill {{ height: 6px; background: {NAVY}; border-radius: 4px; }}

.st-key-card_caveats li, .st-key-card_caveats li p {{ font-size: 0.84rem !important;
  color: {TEXT_SECONDARY}; }}
/* Home: six cards, each fully clickable through its stretched page link */
.st-key-homegrid {{ display: grid !important; gap: 14px;
  grid-template-columns: repeat(3, minmax(0, 1fr)); }}
.st-key-homegrid > * {{ width: 100% !important; min-width: 0; height: 100%; }}
@media (max-width: 1100px) {{
  .st-key-homegrid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 560px) {{ .st-key-homegrid {{ grid-template-columns: 1fr; }} }}
.st-key-homegrid [class*="st-key-card_home"] {{ position: relative; height: 100%;
  cursor: pointer; border-top: 3px solid {NAVY};
  transition: box-shadow .12s, transform .12s, border-color .12s; }}
[class*="st-key-card_home"] div {{ position: static; }}
[class*="st-key-card_home"] a::after {{ content: ""; position: absolute; inset: 0;
  border-radius: 12px; }}
[class*="st-key-card_home"] a, [class*="st-key-card_home"] a:focus-visible {{
  outline: none; box-shadow: none; background: transparent; padding-left: 0; }}
[class*="st-key-card_home"] a p {{ color: {NAVY}; font-weight: 650; }}
.st-key-homegrid [class*="st-key-card_home"]:hover {{ border-color: {NAVY};
  box-shadow: 0 8px 20px rgba(16,42,67,0.16); transform: translateY(-2px); }}
.st-key-homegrid [class*="st-key-card_home"]:focus-within {{
  outline: 3px solid {ORANGE}; outline-offset: 2px; }}
.home-name {{ display: flex; align-items: center; gap: 10px; font-size: 1.08rem;
  font-weight: 700; color: {TEXT_STRONG}; }}
.home-name svg {{ width: 34px; height: 34px; padding: 7px; border-radius: 9px;
  background: #E8EEF5; fill: none; stroke: {NAVY}; stroke-width: 2; flex: none;
  stroke-linecap: round; stroke-linejoin: round; box-sizing: border-box; }}
.home-what {{ color: {TEXT_SECONDARY}; font-size: 0.82rem; margin-top: 6px; }}
.home-num {{ color: {NAVY}; font-size: 1.7rem; font-weight: 700; margin-top: 8px;
  line-height: 1.2; font-variant-numeric: tabular-nums; }}
.home-ctx {{ color: {TEXT_SECONDARY}; font-size: 0.76rem; }}
.takeaways {{ margin: 0; padding: 0; list-style: none; }}
.takeaways li {{ font-size: 0.86rem; line-height: 1.45; margin: 0 0 0.55rem 0;
  padding-left: 0.8rem; border-left: 3px solid {LIGHT_BLUE}; }}
.footnote {{ color: {TEXT_SECONDARY}; font-size: 0.76rem; line-height: 1.45; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 0.76rem;
  color: {TEXT_SECONDARY}; }}
.legend i {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px;
  margin-right: 4px; vertical-align: -2px; }}
.defs {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 24px;
  font-size: 0.84rem; }}
.defs b {{ display: block; color: {NAVY}; }}
@media (max-width: 900px) {{
  .defs {{ grid-template-columns: 1fr; }}
  table.tbl {{ font-size: 0.7rem; }}
  table.tbl th {{ font-size: 0.66rem; }}
  table.tbl th, table.tbl td {{ padding: 0.3rem 0.18rem; }}
  [class*="st-key-card"] {{ padding-left: 0.8rem; padding-right: 0.8rem; }}
  .block-container {{ padding-left: 1rem; padding-right: 1rem; }}
  [data-testid="stHorizontalBlock"] {{ flex-direction: column !important; }}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
    width: 100% !important; flex: 1 1 auto !important; min-width: 100% !important; }}
}}
/* Phones: keep the logo and sidebar button clear of the page header. */
@media (max-width: 640px) {{
  [data-testid="stHeader"] {{ background: {BG}; }}
  .block-container {{ padding-top: 3.8rem; }}
}}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def register_plotly_template() -> None:
    template = go.layout.Template()
    template.layout = go.Layout(
        font=dict(family=FONT, size=12, color=TEXT_SECONDARY),
        title=dict(font=dict(size=14, color=TEXT_STRONG), x=0, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=CATEGORICAL,
        margin=dict(l=52, r=10, t=30, b=36),
        xaxis=dict(automargin=True, gridcolor=BORDER, linecolor=BORDER, zerolinecolor=BORDER,
                   tickfont=dict(size=11)),
        yaxis=dict(automargin=True, gridcolor=BORDER, linecolor=BORDER, zerolinecolor=BORDER,
                   tickfont=dict(size=11)),
        hoverlabel=dict(bgcolor=CARD, bordercolor=BORDER,
                        font=dict(family=FONT, size=12, color=TEXT_STRONG)),
        legend=dict(font=dict(size=11), bgcolor="rgba(0,0,0,0)"),
    )
    pio.templates["portfolio"] = template
    pio.templates.default = "portfolio"


def fig_config() -> dict:
    return {"displayModeBar": False, "responsive": True, "scrollZoom": False}


def fmt_int(x) -> str:
    return "–" if _missing(x) else f"{x:,.0f}"


def fmt_money(x, decimals: int = 2) -> str:
    """Plain number, no currency symbol (the source does not state the currency)."""
    return "–" if _missing(x) else f"{x:,.{decimals}f}"


def fmt_short(x) -> str:
    if _missing(x):
        return "–"
    sign = "-" if x < 0 else ""
    v = abs(x)
    if v >= 1e6:
        return f"{sign}{v / 1e6:,.2f}M"
    if v >= 1e3:
        return f"{sign}{v / 1e3:,.1f}k"
    return f"{sign}{v:,.0f}"


def fmt_pct(x, decimals: int = 1) -> str:
    return "–" if _missing(x) else f"{x:.{decimals}f}%"


def fmt_delta(delta_value, kind: str, invert: bool = False,
              neutral: bool = False) -> tuple[str, str]:
    """Return (text, css class). Arrows carry the direction, colour is secondary."""
    if _missing(delta_value):
        return "no comparable prior period", "na"
    arrow = "▲" if delta_value >= 0 else "▼"
    cls = "up" if delta_value >= 0 else "down"
    if invert:  # lower is better (return rate)
        cls = "down" if delta_value >= 0 else "up"
    if neutral:  # neither good nor bad (concentration)
        cls = "na"
    if kind == "pp":
        return f"{arrow} {abs(delta_value):.2f} pp vs same dates last year", cls
    return f"{arrow} {abs(delta_value):.1f}% vs same dates last year", cls


def sparkline(values, color: str = NAVY, label: str = "") -> str:
    """Tiny inline SVG trend. Needs at least three points; the last one is marked."""
    pts = [float(v) for v in values if not _missing(v)]
    if len(pts) < 3:
        return ""
    lo, hi = min(pts), max(pts)
    span = (hi - lo) or 1.0
    xy = [(2 + 196 * i / (len(pts) - 1), 27 - 24 * (v - lo) / span) for i, v in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    x, y = xy[-1]
    return (f'<div class="spark" title="{escape(label)}">'
            f'<svg viewBox="0 0 200 30" preserveAspectRatio="none" role="img" '
            f'aria-label="{escape(label)}"><polyline points="{line}" fill="none" '
            f'stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke"/>'
            f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{ORANGE}" '
            f'stroke-width="7" stroke-linecap="round" vector-effect="non-scaling-stroke"/>'
            "</svg></div>")


def kpi_card(label: str, value: str, delta: tuple[str, str] | None = None,
             note: str | None = None, spark: str = "") -> str:
    delta_html = ""
    if delta is not None:
        text, cls = delta
        delta_html = f'<div class="kpi-delta {cls}">{text}</div>'
    note_html = f'<div class="kpi-note">{escape(note)}</div>' if note else ""
    size = " small" if len(value) > 12 else ""
    return (f'<div class="kpi"><div class="kpi-label">{escape(label)}</div>'
            f'<div class="kpi-value{size}">{escape(value)}</div>{delta_html}{note_html}'
            f"{spark}</div>")


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def kpi_grid(cards: list[str]) -> None:
    html(f'<div class="kpi-grid">{"".join(cards)}</div>')


def page_header(title: str, eyebrow: str, lead: str, chips: tuple[str, ...] = ()) -> None:
    with st.container(key="hero"):
        html(f'<div class="eyebrow">{escape(eyebrow)}</div>')
        st.title(title)
        chip_html = "".join(f'<span class="chip">{escape(c)}</span>' for c in chips)
        html(f'<div class="lead">{escape(lead)}</div><div class="chips">{chip_html}</div>')


def card(key: str):
    """White surface shared by charts and tables; stretches to the height of its row."""
    return st.container(key=f"card_{key}", height="stretch")


def card_head(finding: str, what: str = "") -> None:
    sub = f'<div class="card-sub">{escape(what)}</div>' if what else ""
    html(f'<div class="card-title">{escape(finding)}</div>{sub}')


def section(title: str) -> None:
    html(f'<div class="section">{escape(title)}</div>')


def footnote(text: str) -> None:
    html(f'<div class="footnote">{escape(text)}</div>')


def table(headers: list[str], rows: list[list[str]], numeric: set[int] = frozenset(),
          max_height: int | None = None) -> None:
    """Static HTML table: wraps text so no column is cut off; numbers are right aligned."""
    def cell(tag: str, i: int, v) -> str:
        cls = ' class="num"' if i in numeric else ""
        return f"<{tag}{cls}>{escape(str(v))}</{tag}>"

    head = "".join(cell("th", i, h) for i, h in enumerate(headers))
    body = "".join("<tr>" + "".join(cell("td", i, v) for i, v in enumerate(r)) + "</tr>"
                   for r in rows)
    style = f' style="max-height:{max_height}px"' if max_height else ""
    html(f'<div class="tbl-wrap"{style}><table class="tbl"><thead><tr>{head}</tr></thead>'
         f"<tbody>{body}</tbody></table></div>")


def bar_list(items: list[tuple[str, str, float]]) -> None:
    """(label, value text, raw value) rows with a proportional bar."""
    top = max((v for _, _, v in items), default=0) or 1
    rows = "".join(
        f'<div><div class="bar-row"><span>{escape(str(name))}</span><b>{escape(text)}</b></div>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{max(v, 0) / top * 100:.1f}%">'
        "</div></div></div>"
        for name, text, v in items)
    html(f'<div class="bars">{rows}</div>')


def page_link(page: str, label: str) -> None:
    try:
        st.page_link(page, label=label, icon=":material/arrow_forward:")
    except Exception:  # a view run on its own (tests) has no page registry
        st.caption(label)


def _missing(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))
