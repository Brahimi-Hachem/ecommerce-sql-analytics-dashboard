"""KPI arithmetic on top of the cached aggregates in core.data. No ML, no profit, no forecasts.

Comparison rules (from the brief):
- Deltas compare the selected dates with the same dates one year earlier. They are shown only
  when the whole earlier window is inside the data.
- A partial month (the data ends 9 Dec 2011) is compared only with the same days of the
  previous year (1-9 Dec 2010). Its MoM is not shown because the month is not complete.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import pandas as pd

from core import data

KPI_DEFINITIONS = [
    ("Net revenue", "Sum of line amounts. Returns and cancellation lines are negative. "
     "Source currency, not stated in the file; no currency symbol is shown."),
    ("Gross sales", "Sum of line amounts on non-return lines."),
    ("Returns value", "Absolute sum of return lines (shown as a positive amount)."),
    ("Return rate", "Returns value / gross sales."),
    ("Orders", "Distinct invoice numbers, excluding cancellation invoices."),
    ("Average order value (AOV)", "Net revenue / orders. An approximation: returns stay in "
     "the numerator, as in q05."),
    ("Items per order", "Units on non-return lines / orders."),
    ("Known buyers", "Distinct known Customer IDs on any line in the period. Lines without a "
     "Customer ID (22% of lines) are excluded from every customer metric."),
    ("Repeat-customer rate", "Known customers with 2 or more orders / known customers with at "
     "least 1 order, inside the selected period."),
    ("Top-10 share", "Net revenue of the 10 largest products / net revenue of all products "
     "with positive net revenue (q02 rule)."),
    ("Pareto products", "Products needed to reach 80% of positive product net revenue, and "
     "that count as a share of all positive products (q02 class A)."),
    ("Month-1 retention", "Share of a cohort (customers by first purchase month) that buys "
     "again one month later, weighted by cohort size (q04). Full history, not filtered by "
     "date. The Nov 2011 cohort is included although Dec 2011 ends on the 9th."),
    ("RFM segments", "Q3 quintile scores on full history. Recency, frequency and monetary "
     "ties are broken by customer ID. Scores are never recomputed for a country filter."),
    ("Last 12 months", "10 Dec 2010 to 9 Dec 2011, compared with 10 Dec 2009 to 9 Dec 2010."),
    ("Partial month", "A month cut by the selected dates or by the end of the data (9 Dec "
     "2011). Only the selected days are counted, it has no MoM, and its YoY compares the same "
     "days one year earlier."),
    ("Dec 2009 cohort", "Includes customers who already existed before the data starts "
     "(1 Dec 2009)."),
]


def shift_year(d: dt.date, years: int = -1) -> dt.date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 Feb
        return d.replace(year=d.year + years, day=28)


def prior_window(start: dt.date, end: dt.date, lo: dt.date) -> tuple[dt.date, dt.date] | None:
    """Same dates one year earlier, or None when that window starts before the data."""
    ps, pe = shift_year(start), shift_year(end)
    return (ps, pe) if ps >= lo else None


def pct_change(cur, prev) -> float | None:
    if cur is None or prev is None or pd.isna(cur) or pd.isna(prev) or prev == 0:
        return None
    return 100.0 * (cur - prev) / abs(prev)


def pp_change(cur, prev) -> float | None:
    if cur is None or prev is None or pd.isna(cur) or pd.isna(prev):
        return None
    return cur - prev


def kpis(start: dt.date, end: dt.date, keys: tuple[int, ...]) -> dict:
    t = data.totals(start, end, keys)
    co = data.customer_orders(start, end, keys)
    pr = data.products(start, end, keys)
    pos = pr[pr.net_revenue > 0]
    total_pos = float(pos.net_revenue.sum())
    net, orders, gross = t["net_revenue"], t["orders"], t["gross_sales"]
    repeat = int((co.orders >= 2).sum()) if len(co) else 0
    buyers = int(len(co))
    a_count = int((pos.pareto_class == "A").sum())
    return {
        **t,
        "aov": net / orders if orders else None,
        "items_per_order": t["units_sold"] / orders if orders else None,
        "return_rate_pct": 100 * t["returns_value"] / gross if gross else None,
        "repeat_rate_pct": 100 * repeat / buyers if buyers else None,
        "repeat_customers": repeat,
        "buyers_with_order": buyers,
        "top10_share_pct": (100 * float(pos.head(10).net_revenue.sum()) / total_pos
                            if total_pos > 0 else None),
        "pareto_products": a_count,
        "positive_products": int(len(pos)),
        "pareto_product_pct": 100 * a_count / len(pos) if len(pos) else None,
    }


@dataclass(frozen=True)
class Delta:
    value: float | None
    kind: str  # "pct" for relative change, "pp" for percentage-point change


def deltas(cur: dict, prev: dict | None) -> dict[str, Delta]:
    """Compare the current window with the same window one year earlier."""
    def rel(key):
        return Delta(pct_change(cur[key], prev[key]) if prev else None, "pct")

    def pp(key):
        return Delta(pp_change(cur[key], prev[key]) if prev else None, "pp")

    return {
        "net_revenue": rel("net_revenue"),
        "orders": rel("orders"),
        "aov": rel("aov"),
        "items_per_order": rel("items_per_order"),
        "return_rate_pct": pp("return_rate_pct"),
        "repeat_rate_pct": pp("repeat_rate_pct"),
        "top10_share_pct": pp("top10_share_pct"),
    }


def month_end(d: dt.date) -> dt.date:
    return (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)


def growth_table(monthly: pd.DataFrame, end: dt.date, keys: tuple[int, ...],
                 start: dt.date | None = None) -> pd.DataFrame:
    """One row per month that touches [start, end], counting only the selected days.

    A month is partial when the dates (or the end of the data) cut it. A partial month has no
    MoM, neither does the month after a month cut by the start date, and its YoY compares the
    same days one year earlier. No YoY when those days are before the data starts.
    """
    lo = data.bounds()[0]
    start = start or lo
    values = ["net_revenue", "gross_sales", "returns_value", "orders", "units_sold"]
    full = {pd.Timestamp(r.month_start).date(): r for r in monthly.itertuples()}
    rows = []
    for ms, rec in sorted(full.items()):
        last = month_end(ms)
        if last < start or ms > end:
            continue
        day_from, day_to = max(ms, start), min(last, end)
        partial = day_from > ms or day_to < last
        if partial:
            t = data.totals(day_from, day_to, keys)
            if not t["lines"]:
                continue
        else:
            t = {c: getattr(rec, c) for c in values}
        row = {"month_start": ms, "year_month": f"{ms:%Y-%m}", "day_from": day_from,
               "day_to": day_to, "is_partial": partial, **{c: t[c] for c in values}}

        prev_ms = (ms - dt.timedelta(days=1)).replace(day=1)
        prev = full.get(prev_ms)
        prev_cut = prev_ms < start <= month_end(prev_ms)
        row["mom_pct"] = (None if partial or prev is None or prev_cut
                          else pct_change(t["net_revenue"], prev.net_revenue))

        p_from, p_to = shift_year(day_from), shift_year(day_to)
        prior = None
        if p_from >= lo:
            pt = data.totals(p_from, p_to, keys)
            prior = pt["net_revenue"] if pt["lines"] else None
        row["prior_net"] = prior
        row["yoy_pct"] = pct_change(t["net_revenue"], prior)
        if prior is None:
            row["yoy_basis"] = "no prior-year data"
        elif partial:
            row["yoy_basis"] = f"{p_from.day}-{p_to.day} {p_from:%b %Y} (like-for-like)"
        else:
            row["yoy_basis"] = "same month, prior year"
        rows.append(row)
    cols = ["month_start", "year_month", "day_from", "day_to", "is_partial", *values,
            "mom_pct", "prior_net", "yoy_pct", "yoy_basis"]
    return pd.DataFrame(rows, columns=cols)


def month1_retention(cohorts: pd.DataFrame, hi: dt.date) -> dict:
    """Month-1 retention weighted by cohort size (q04), and the same figure without the cohort
    whose month 1 is the unfinished last month of the data."""
    r1 = cohorts[cohorts.months_since_first == 1]

    def rate(df) -> float | None:
        return 100 * df.active_customers.sum() / df.cohort_size.sum() if len(df) else None

    cut = None
    if hi < month_end(hi):
        cut = (hi.replace(day=1) - dt.timedelta(days=1)).replace(day=1)
        if f"{cut:%Y-%m}" not in set(r1.cohort_month):
            cut = None
    return {"rate": rate(r1), "cut_cohort": cut,
            "rate_without_cut": rate(r1[r1.cohort_month != f"{cut:%Y-%m}"]) if cut else None}


def month1_note(m: dict, hi: dt.date) -> str:
    if not m["cut_cohort"] or m["rate_without_cut"] is None:
        return ""
    return (f"The {m['cut_cohort']:%b %Y} cohort's month 1 was only observed to "
            f"{hi.day} {hi:%b}; without it the figure is {m['rate_without_cut']:.1f}%.")


def month_labels(m: pd.DataFrame) -> list[str]:
    return [f"{ms:%b %Y}" + ("*" if p else "")
            for ms, p in zip(m.month_start, m.is_partial, strict=True)]


def partial_note(m: pd.DataFrame) -> str:
    """Footnote naming the days each starred month covers; empty when none is partial."""
    parts = [f"{r.month_start:%b %Y} = {r.day_from.day}-{r.day_to.day} {r.month_start:%b} only"
             for r in m[m.is_partial.astype(bool)].itertuples()]
    return f"* Partial month: {'; '.join(parts)}." if parts else ""


def takeaways(cur: dict, deltas_: dict[str, Delta], peak: tuple[str, float] | None,
              top_country: tuple[str, float] | None, top_product: tuple[str, float] | None,
              window_label: str) -> list[str]:
    """Sentences built only from the numbers passed in."""
    lines: list[str] = []
    if not cur.get("lines"):
        return ["No sales match the current filters."]
    nd = deltas_["net_revenue"].value
    tail = (f", {nd:+.1f}% against the same dates a year earlier" if nd is not None
            else "; no full prior-year window in the data for a comparison")
    lines.append(f"Net revenue {cur['net_revenue']:,.0f} for {window_label}{tail}.")
    if cur.get("return_rate_pct") is not None:
        rd = deltas_["return_rate_pct"].value
        extra = f" ({rd:+.2f} pp year on year)" if rd is not None else ""
        lines.append(f"Returns take {cur['return_rate_pct']:.1f}% of gross sales{extra}.")
    if cur.get("top10_share_pct") is not None:
        lines.append(f"The 10 best products make {cur['top10_share_pct']:.1f}% of net revenue; "
                     f"{cur['pareto_products']:,} of {cur['positive_products']:,} products "
                     f"reach 80%.")
    if cur.get("repeat_rate_pct") is not None:
        lines.append(f"{cur['repeat_rate_pct']:.1f}% of known buyers in this period placed 2 "
                     f"or more orders (known buyers only; 22% of lines have no Customer ID).")
    if peak:
        lines.append(f"Best month in the period: {peak[0]} with {peak[1]:,.0f} net revenue.")
    if top_country:
        lines.append(f"{top_country[0]} is {top_country[1]:.1f}% of net revenue in the period.")
    if top_product:
        lines.append(f"Top product: {top_product[0]} ({top_product[1]:.1f}% of net revenue).")
    return lines
