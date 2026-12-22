"""Plotly figure builders. All colours come from core.theme (PALETTE.md)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from core import metrics, theme

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HEAT_SCALE = [[0, theme.HEAT[0]], [0.5, theme.HEAT[1]], [1, theme.HEAT[2]]]
BIN_EDGES = [1_000, 5_000, 20_000, 50_000, 150_000, 500_000]
BIN_LABELS = ["under 1k", "1k to 5k", "5k to 20k", "20k to 50k", "50k to 150k",
              "150k to 500k", "500k and more"]


def _short_label(text: str, n: int = 28) -> str:
    text = str(text)
    return text if len(text) <= n else text[: n - 1] + "…"


def monthly_columns(m: pd.DataFrame, compare: bool = True, height: int = 340) -> go.Figure:
    """Monthly columns (partial months pale and starred), with the prior year as a line."""
    labels = metrics.month_labels(m)
    fig = go.Figure()
    for partial, name, colour in ((False, "Selected dates", theme.NAVY),
                                  (True, "Partial month*", theme.LIGHT_BLUE)):
        idx = [i for i, p in enumerate(m.is_partial) if bool(p) is partial]
        if idx:
            fig.add_bar(x=[labels[i] for i in idx], y=m.net_revenue.iloc[idx], name=name,
                        marker_color=colour, customdata=m[["orders"]].iloc[idx].values,
                        hovertemplate="<b>%{x}</b><br>Net revenue %{y:,.0f}<br>Orders "
                                      "%{customdata[0]:,}<extra></extra>")
    has_prior = compare and m.prior_net.notna().any()
    if has_prior:
        fig.add_scatter(
            x=labels, y=m.prior_net, name="Same days a year earlier", mode="lines+markers",
            line=dict(color=theme.ORANGE, width=2.5), marker=dict(size=7),
            hovertemplate="<b>%{x}</b><br>Year earlier %{y:,.0f}<extra></extra>")
    fig.update_layout(height=height, bargap=0.28, barmode="overlay",
                      showlegend=bool(has_prior),
                      margin=dict(t=30 if has_prior else 8),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
                      yaxis=dict(tickformat="~s", title=None, rangemode="tozero"),
                      xaxis=dict(title=None, type="category", showgrid=False,
                                 categoryorder="array", categoryarray=labels))
    return fig


def _text_on(value: float, zmax: float) -> str:
    """Black or white, whichever contrasts more with the heat-scale colour of this cell."""
    t = min(max(value / zmax, 0.0), 1.0) if zmax else 0.0
    i = 0 if t <= 0.5 else 1
    f = (t - 0.5 * i) / 0.5
    a, b = theme.HEAT[i], theme.HEAT[i + 1]

    def channel(k: int) -> float:
        c = (int(a[k:k + 2], 16) * (1 - f) + int(b[k:k + 2], 16) * f) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)
    return "#000000" if (lum + 0.05) / 0.05 >= 1.05 / (lum + 0.05) else "#FFFFFF"


def weekday_hour_heatmap(df: pd.DataFrame, value: str, unit: str) -> go.Figure:
    hours = list(range(int(df.hour.min()), int(df.hour.max()) + 1))  # skip the empty night
    days = [d for d in range(1, 8) if d in set(df.isodow)]
    grid = df.pivot(index="isodow", columns="hour", values=value).reindex(
        index=days, columns=hours)
    fig = go.Figure(go.Heatmap(
        z=grid.values, x=[f"{h:02d}h" for h in hours], y=[DAYS[d - 1] for d in days],
        colorscale=HEAT_SCALE,
        hovertemplate=f"%{{y}} %{{x}}<br>{unit} %{{z:,.0f}}<extra></extra>",
        hoverongaps=False,
        colorbar=dict(title=None, thickness=10, outlinewidth=0, tickformat="~s"),
        xgap=2, ygap=2,
    ))
    fig.update_layout(height=60 + 36 * len(days),
                      xaxis=dict(title=None, showgrid=False, zeroline=False, type="category"),
                      yaxis=dict(autorange="reversed", title=None, showgrid=False,
                                 zeroline=False))
    return fig


def _hbar(labels, values, color, customdata, hover, row: int = 27) -> go.Figure:
    fig = go.Figure(go.Bar(
        x=values, y=list(range(len(labels))), orientation="h", marker_color=color,
        customdata=customdata, hovertemplate=hover,
    ))
    fig.update_layout(height=max(130, row * len(labels) + 45), bargap=0.3,
                      xaxis=dict(tickformat="~s", title=None),
                      yaxis=dict(title=None, showgrid=False, tickmode="array",
                                 tickvals=list(range(len(labels))),
                                 ticktext=[_short_label(t) for t in labels], automargin=True))
    return fig


def top_products_bar(df: pd.DataFrame, n: int = 15) -> go.Figure:
    top = df.head(n).iloc[::-1]
    return _hbar(list(top.description), top.net_revenue, theme.NAVY,
                 top[["description", "stock_code"]].values,
                 "<b>%{customdata[0]}</b><br>Code %{customdata[1]}<br>Net revenue %{x:,.0f}"
                 "<extra></extra>")


def returns_bar(df: pd.DataFrame, n: int = 10) -> go.Figure:
    top = df.sort_values("returns_value", ascending=False).head(n).iloc[::-1]
    data_ = top[["description", "return_rate_pct"]].fillna({"return_rate_pct": 0}).values
    return _hbar(list(top.description), top.returns_value, theme.VERMILLION, data_,
                 "<b>%{customdata[0]}</b><br>Returns value %{x:,.0f}<br>Return rate "
                 "%{customdata[1]:.1f}%<extra></extra>", row=34)


def country_bar(df: pd.DataFrame, n: int = 15) -> go.Figure:
    top = df.head(n).iloc[::-1]
    return _hbar(list(top.country), top.net_revenue, theme.NAVY,
                 top[["country", "net_revenue_share_pct", "orders"]].values,
                 "<b>%{customdata[0]}</b><br>Net revenue %{x:,.0f}<br>Share "
                 "%{customdata[1]:.1f}%<br>Orders %{customdata[2]:,}<extra></extra>", row=25)


def pareto_curve(positive: pd.DataFrame, product_pct: float | None,
                 height: int = 380) -> go.Figure:
    n = len(positive)
    x = [100 * (i + 1) / n for i in range(n)] if n else []
    y = positive.cumulative_share_pct.tolist() if n else []
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines", line=dict(color=theme.NAVY, width=3), fill="tozeroy",
        fillcolor="rgba(86,180,233,0.16)",
        hovertemplate="Top %{x:.1f}% of products<br>%{y:.1f}% of net revenue<extra></extra>",
    ))
    fig.add_hline(y=80, line=dict(color=theme.GREY, dash="dash", width=1),
                  annotation_text="80% of revenue", annotation_position="bottom right")
    if product_pct is not None:
        fig.add_vline(x=product_pct, line=dict(color=theme.ORANGE, dash="dot", width=2.5))
    fig.update_layout(height=height, showlegend=False,
                      xaxis=dict(title="Products, ranked by revenue", ticksuffix="%",
                                 range=[0, 100]),
                      yaxis=dict(title="Cumulative net revenue", ticksuffix="%",
                                 range=[0, 101]))
    return fig


def line_trend(m: pd.DataFrame) -> go.Figure:
    """Monthly line for one product; months cut by the selected dates are hollow points."""
    fig = go.Figure(go.Scatter(
        x=[f"{ms:%b %Y}" + ("*" if p else "")
           for ms, p in zip(m.month_start, m.is_partial, strict=True)],
        y=m.net_revenue, mode="lines+markers", line=dict(color=theme.NAVY, width=2.5),
        marker=dict(size=8, color=[theme.CARD if p else theme.NAVY for p in m.is_partial],
                    line=dict(color=theme.NAVY, width=2)),
        hovertemplate="%{x}<br>%{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(height=260, showlegend=False,
                      yaxis=dict(tickformat="~s", rangemode="tozero"),
                      xaxis=dict(type="category", showgrid=False))
    return fig


def segment_bars(seg: pd.DataFrame) -> go.Figure:
    seg = seg.iloc[::-1]
    fig = go.Figure()
    for col, name, colour in (("customer_share_pct", "Share of customers", theme.LIGHT_BLUE),
                              ("revenue_share_pct", "Share of scored revenue", theme.NAVY)):
        fig.add_bar(y=seg.segment, x=seg[col], orientation="h", name=name, marker_color=colour,
                    text=[f"{v:.0f}%" for v in seg[col]], textposition="outside",
                    cliponaxis=False, hovertemplate="%{y}<br>%{x:.1f}%<extra></extra>")
    fig.update_layout(barmode="group", height=360, bargap=0.25, margin=dict(r=36, t=34),
                      xaxis=dict(ticksuffix="%", title=None),
                      yaxis=dict(title=None, showgrid=False, automargin=True),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  traceorder="normal"))
    return fig


def cohort_heatmap(pivot: pd.DataFrame) -> go.Figure:
    z = pivot.values
    zmax = max(40.0, float(pd.Series(z.ravel()).max(skipna=True) or 0))
    x = [f"M{c}" for c in pivot.columns]
    y = list(pivot.index)
    fig = go.Figure(go.Heatmap(
        z=z, x=x, y=y, colorscale=HEAT_SCALE, zmin=0, zmax=zmax, hoverongaps=False,
        hovertemplate="Cohort %{y}<br>%{x}: %{z:.1f}% still buying<extra></extra>",
        showscale=False, xgap=2, ygap=2,
    ))
    notes = [dict(x=x[j], y=y[i], text=f"{v:.0f}", showarrow=False,
                  font=dict(size=11, color=_text_on(v, zmax)))
             for i, row in enumerate(z) for j, v in enumerate(row) if not pd.isna(v)]
    fig.update_layout(height=max(160, 23 * len(y) + 50), annotations=notes,
                      margin=dict(t=28),
                      yaxis=dict(autorange="reversed", title=None, showgrid=False,
                                 zeroline=False, type="category", automargin=True),
                      xaxis=dict(side="top", title=None, showgrid=False, zeroline=False))
    return fig


def map_bin(value: float) -> int:
    return sum(value >= edge for edge in BIN_EDGES)


def choropleth(df: pd.DataFrame, europe: bool = False) -> go.Figure:
    """Binned colours; countries without sales stay grey (the land colour)."""
    n = len(theme.BINS)
    scale = [[(i + k) / n, c] for i, c in enumerate(theme.BINS) for k in (0, 1)]
    fig = go.Figure(go.Choropleth(
        locations=df.iso3, z=df.net_revenue.map(map_bin), locationmode="ISO-3",
        zmin=-0.5, zmax=n - 0.5, colorscale=scale, showscale=False,
        marker_line_color="#FFFFFF", marker_line_width=0.6,
        customdata=df[["country", "orders", "net_revenue_share_pct", "net_revenue"]].values,
        hovertemplate="<b>%{customdata[0]}</b><br>Net revenue %{customdata[3]:,.0f}<br>"
                      "Share %{customdata[2]:.2f}%<br>Orders %{customdata[1]:,}<extra></extra>",
    ))
    geo = dict(showframe=False, showcoastlines=False, showland=True, landcolor=theme.NO_DATA,
               showcountries=True, countrycolor="#FFFFFF", showocean=False, showlakes=False,
               bgcolor="rgba(0,0,0,0)", resolution=50)
    if europe:
        geo.update(projection=dict(type="mercator"), lonaxis=dict(range=[-28, 58]),
                   lataxis=dict(range=[34, 71]))
    else:
        geo.update(projection=dict(type="equirectangular", rotation=dict(lon=0)),
                   lonaxis=dict(range=[-180, 180]), lataxis=dict(range=[-56, 84]))
    fig.update_geos(**geo)
    fig.update_layout(height=520 if europe else 430, margin=dict(l=0, r=0, t=0, b=0))
    return fig
