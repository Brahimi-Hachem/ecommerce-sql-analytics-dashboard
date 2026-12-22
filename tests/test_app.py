"""Dashboard checks: KPIs against the reconciled totals and q01-q05, plus Streamlit AppTest
runs of every page (including an empty filter result). Skipped until the pipeline has run."""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from ecommerce_sql_analytics.warehouse import DEFAULT_DB

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
OUTPUTS = ROOT / "outputs"
VIEWS = sorted(p for p in (APP / "views").glob("*.py") if not p.name.startswith("__"))

pytestmark = pytest.mark.skipif(
    not (ROOT / "data" / "exports" / "fact_sales.parquet").exists(),
    reason="run ./tasks.ps1 build first",
)

if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from core import charts, data, metrics, theme  # noqa: E402
from core import countries as iso  # noqa: E402
from core.filters import last_12_months  # noqa: E402

LO, HI = dt.date(2009, 12, 1), dt.date(2011, 12, 9)

# data/warehouse.duckdb is not committed (the Parquet exports are).
needs_db = pytest.mark.skipif(not DEFAULT_DB.exists(), reason="needs data/warehouse.duckdb")


@pytest.fixture(scope="module")
def full():
    return metrics.kpis(LO, HI, ())


def test_bounds_and_reconciled_totals(full):
    assert data.bounds() == (LO, HI)
    assert full["net_revenue"] == pytest.approx(18_963_099.03, abs=0.005)
    assert full["lines"] == 1_032_905
    assert data.reconciliation_live()["fact_rows"] == 1_032_905
    assert full["returns_value"] == pytest.approx(474_003.14, abs=0.005)
    assert full["gross_sales"] == pytest.approx(19_437_102.17, abs=0.005)
    assert full["orders"] == 39_513
    assert full["known_buyers"] == 5_875
    assert full["positive_products"] == 4_688
    assert full["pareto_products"] == 1_038  # 22% of products make 80%


def test_q01_monthly_matches_csv():
    q01 = pd.read_csv(OUTPUTS / "q01_monthly_revenue.csv")
    m = data.monthly(())
    assert len(m) == len(q01) == 25
    assert list(m.year_month) == list(q01.year_month)
    assert (m.net_revenue.round(2).values == q01.net_revenue.values).all()
    assert (m.orders.values == q01.orders.values).all()
    assert (m.known_buyers.values == q01.known_customers.values).all()
    assert bool(m.is_partial.iloc[-1]) and not m.is_partial.iloc[-2]


def test_partial_december_is_compared_like_for_like_only():
    m = data.monthly(())
    g = metrics.growth_table(m, HI, ())
    dec = g.iloc[-1]
    assert dec.year_month == "2011-12"
    assert dec.mom_pct is None or pd.isna(dec.mom_pct)
    assert dec.yoy_basis.startswith("1-9 Dec 2010")
    assert dec.yoy_pct > 0  # the q01 CSV shows -41.95% because it uses the full Dec 2010


@needs_db
def test_partial_december_yoy_matches_the_warehouse():
    dec = metrics.growth_table(data.monthly(()), HI, ()).iloc[-1]
    con = duckdb.connect(str(DEFAULT_DB), read_only=True)
    try:
        cur, prev = con.execute("""
            SELECT
              sum(line_amount) FILTER (
                  WHERE invoice_ts >= '2011-12-01' AND invoice_ts < '2011-12-10'),
              sum(line_amount) FILTER (
                  WHERE invoice_ts >= '2010-12-01' AND invoice_ts < '2010-12-10')
            FROM fact_sales
        """).fetchone()
    finally:
        con.close()
    expected = 100 * (float(cur) - float(prev)) / abs(float(prev))
    assert dec.yoy_pct == pytest.approx(expected, rel=1e-9)


def test_q02_products_match_csv():
    q02 = pd.read_csv(OUTPUTS / "q02_top_products_pareto.csv")
    p = data.products(LO, HI, ())
    pos = p[p.net_revenue > 0].reset_index(drop=True)
    assert list(pos.stock_code) == list(q02.stock_code)
    assert (pos.pareto_class.values == q02.pareto_class.values).all()
    assert pos.net_revenue.round(2).tolist() == pytest.approx(q02.net_revenue.tolist(), abs=0.005)


@needs_db
def test_q03_rfm_csv_is_reproducible():
    con = duckdb.connect(str(DEFAULT_DB), read_only=True)
    try:
        sql = (ROOT / "sql" / "queries" / "q03_rfm_segments.sql").read_text(encoding="utf-8")
        first = con.execute(sql).df()
        second = con.execute(sql).df()
    finally:
        con.close()
    saved = pd.read_csv(OUTPUTS / "q03_rfm_segments.csv")
    # The tie-breaker makes the quintiles deterministic: two runs and the CSV agree.
    pd.testing.assert_frame_equal(first, second)
    pd.testing.assert_frame_equal(first, saved, check_dtype=False)


def test_q03_rfm_csv_is_used_by_app():
    rf = data.rfm()
    assert len(rf) == 5_832
    counts = rf.segment.value_counts()
    assert counts["Champions"] == 1_456
    assert counts["Hibernating"] == 1_509
    assert rf.main_country.notna().all()


def test_q04_cohorts_match_csv_and_month1_retention():
    q04 = pd.read_csv(OUTPUTS / "q04_cohort_retention.csv")
    co = data.cohorts(())
    assert len(co) == len(q04) == 247
    assert (co.active_customers.values == q04.active_customers.values).all()
    assert (co.cohort_size.values == q04.cohort_size.values).all()
    r1 = co[co.months_since_first == 1]
    assert 100 * r1.active_customers.sum() / r1.cohort_size.sum() == pytest.approx(23.04,
                                                                                    abs=0.01)


def test_q05_countries_match_csv_and_iso_mapping():
    q05 = pd.read_csv(OUTPUTS / "q05_country_performance.csv").set_index("country")
    c = data.countries(LO, HI, ()).set_index("country")
    assert set(c.index) == set(q05.index)
    assert (c.loc[q05.index, "orders"].values == q05.orders.values).all()
    assert (c.loc[q05.index, "known_customers"].values == q05.known_customers.values).all()
    assert c.loc[q05.index, "net_revenue"].round(2).tolist() == pytest.approx(
        q05.net_revenue.tolist(), abs=0.005)
    unmapped = sorted(n for n in c.index if iso.to_iso3(n) is None)
    assert unmapped == ["Channel Islands", "European Community", "Unspecified", "West Indies"]
    assert c.loc[iso.UK_NAME, "net_revenue"] / c.net_revenue.sum() > 0.85


def test_country_selection_matches_q05_row():
    key = data.country_keys(("Netherlands",))
    nl = metrics.kpis(LO, HI, key)
    row = pd.read_csv(OUTPUTS / "q05_country_performance.csv").set_index("country").loc[
        "Netherlands"]
    assert nl["net_revenue"] == pytest.approx(row.net_revenue, abs=0.005)
    assert nl["orders"] == row.orders


def test_prior_window_and_deltas():
    assert metrics.prior_window(dt.date(2010, 12, 1), dt.date(2011, 12, 9), LO) == (
        dt.date(2009, 12, 1), dt.date(2010, 12, 9))
    assert metrics.prior_window(LO, HI, LO) is None  # full history has no prior year
    d = metrics.deltas({"net_revenue": 110.0, "orders": 1, "aov": 1, "items_per_order": 1,
                        "return_rate_pct": 2.0, "repeat_rate_pct": 50.0,
                        "top10_share_pct": 10.0},
                       {"net_revenue": 100.0, "orders": 1, "aov": 1, "items_per_order": 1,
                        "return_rate_pct": 1.5, "repeat_rate_pct": 50.0,
                        "top10_share_pct": 12.0})
    assert d["net_revenue"].value == pytest.approx(10.0)
    assert d["return_rate_pct"].value == pytest.approx(0.5)
    assert d["top10_share_pct"].value == pytest.approx(-2.0)


def test_last_12_months_is_exactly_12_months_with_a_full_prior_window():
    start = last_12_months(HI)
    assert start == dt.date(2010, 12, 10)
    assert (HI - start).days + 1 == 365
    assert metrics.prior_window(start, HI, LO) == (dt.date(2009, 12, 10), dt.date(2010, 12, 9))
    assert last_12_months(dt.date(2012, 2, 29)) == dt.date(2011, 3, 1)


def test_months_cut_by_the_window_are_partial_and_compared_like_for_like():
    start = last_12_months(HI)
    g = metrics.growth_table(data.monthly(()), HI, (), start)
    assert list(g.year_month)[0] == "2010-12" and len(g) == 13
    assert list(g.is_partial) == [True] + [False] * 11 + [True]
    first, jan, feb = g.iloc[0], g.iloc[1], g.iloc[2]
    assert g.net_revenue.sum() == pytest.approx(
        metrics.kpis(start, HI, ())["net_revenue"], abs=0.01)
    assert pd.isna(first.mom_pct) and pd.isna(jan.mom_pct) and not pd.isna(feb.mom_pct)
    assert first.yoy_basis == "10-31 Dec 2009 (like-for-like)"
    prior = data.totals(dt.date(2009, 12, 10), dt.date(2009, 12, 31), ())["net_revenue"]
    assert first.prior_net == pytest.approx(prior)
    assert "Dec 2010 = 10-31 Dec only" in metrics.partial_note(g)
    assert metrics.month_labels(g)[0] == "Dec 2010*"


def test_month_window_without_prior_data_or_sales():
    g = metrics.growth_table(data.monthly(()), dt.date(2010, 1, 15), (), dt.date(2009, 12, 5))
    assert list(g.is_partial) == [True, True]
    assert g.yoy_pct.isna().all() and g.mom_pct.isna().all()
    gap = metrics.growth_table(data.monthly(()), dt.date(2011, 1, 2), (), dt.date(2010, 12, 25))
    assert gap.empty


def test_presentation_rules():
    assert theme.fmt_delta(0.2, "pp", neutral=True)[1] == "na"
    assert charts._text_on(50, 50) == "#FFFFFF" and charts._text_on(2, 50) == "#000000"
    assert [charts.map_bin(v) for v in (-5, 999, 1_000, 600_000)] == [0, 0, 1, 6]

def test_month1_retention_names_the_cut_cohort():
    m = metrics.month1_retention(data.cohorts(()), HI)
    assert m["rate"] == pytest.approx(23.04, abs=0.01)
    assert m["cut_cohort"] == dt.date(2011, 11, 1)
    assert round(m["rate_without_cut"], 1) == 23.3
    assert "Nov 2011" in metrics.month1_note(m, HI)


# AppTest: every page, default filters and an empty result.

def _run(view: str, setup=None) -> AppTest:
    at = AppTest.from_file(str(APP / "views" / view), default_timeout=180)
    if setup:
        setup(at)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _empty_setup(at: AppTest) -> None:
    # 25 Dec 2010 to 2 Jan 2011 has no invoices in the file (store closure).
    at.session_state["f_preset"] = "Custom dates"
    at.session_state["f_custom"] = (dt.date(2010, 12, 25), dt.date(2011, 1, 2))


@pytest.mark.parametrize("view", [p.name for p in VIEWS if p.name != "customers.py"])
def test_page_runs_with_default_filters(view):
    at = _run(view)
    assert len(at.title) == 1


def test_customers_page_runs_and_country_selection_keeps_scores():
    at = _run("customers.py")
    assert any("Scored customers" in m.value or "Cohort" in m.value for m in at.markdown)
    at = _run("customers.py", setup=lambda a: a.session_state.__setitem__(
        "f_countries", ["Netherlands"]))
    assert any("main country is Netherlands" in c.value for c in at.caption)


@pytest.mark.parametrize("view", [p.name for p in VIEWS
                                  if p.name not in ("customers.py", "quality.py", "home.py")])
def test_page_empty_filter_shows_empty_state(view):
    at = _run(view, setup=_empty_setup)
    assert any("No sales match these filters" in i.value for i in at.info)


def test_countries_page_toggle_and_empty_selection_state():
    at = _run("countries.py")
    assert at.toggle(key="exclude_uk").value is True
    at = _run("countries.py", setup=lambda a: a.session_state.__setitem__("exclude_uk", False))
    assert at.toggle(key="exclude_uk").value is False


def test_app_entry_point_runs():
    at = AppTest.from_file(str(APP / "main.py"), default_timeout=180)
    at.run()
    assert not at.exception


@pytest.mark.parametrize("view", [p.name for p in VIEWS])
def test_page_runs_with_one_country_and_custom_dates(view):
    def setup(at: AppTest) -> None:
        at.session_state["f_preset"] = "Custom dates"
        at.session_state["f_custom"] = (dt.date(2011, 3, 15), dt.date(2011, 6, 10))
        at.session_state["f_countries"] = ["France"]

    _run(view, setup=setup)


def test_countries_uk_only_selection_with_toggle_on():
    at = _run("countries.py", setup=lambda a: a.session_state.__setitem__(
        "f_countries", ["United Kingdom"]))
    assert any("Only the UK is selected" in i.value for i in at.info)


@pytest.mark.parametrize("view", ["executive.py", "sales.py"])
def test_custom_end_date_limits_the_monthly_view(view):
    def setup(at: AppTest) -> None:
        at.session_state["f_preset"] = "Custom dates"
        at.session_state["f_custom"] = (dt.date(2011, 3, 15), dt.date(2011, 6, 10))

    text = " ".join(m.value for m in _run(view, setup=setup).markdown)
    assert "Jun 2011 = 1-10 Jun only" in text
    assert "period: May 2011" in text or "peaked in May 2011" in text  # not November


# Real page switches through the entry point.

FRANCE_RANGE = (dt.date(2011, 3, 15), dt.date(2011, 6, 10))


def _app() -> AppTest:
    at = AppTest.from_file(str(APP / "main.py"), default_timeout=180)
    at.run()
    return at


def _go(at: AppTest, view: str) -> AppTest:
    at.switch_page(f"views/{view}.py").run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _chosen(at: AppTest):
    store = at.session_state["_filters"]
    return store["f_preset"], tuple(store["f_custom"]), list(store["f_countries"])


def test_home_is_the_default_page_with_six_cards():
    at = _app()
    assert at.title[0].value == "Home"
    assert sum('class="home-num"' in m.value for m in at.markdown) == 6


@pytest.mark.parametrize("via", ["sales", "customers", "quality", "home"])
def test_filters_survive_page_switches(via):
    at = _go(_app(), "executive")
    at.selectbox(key="f_preset").set_value("Custom dates").run()
    at.date_input(key="f_custom").set_value(FRANCE_RANGE).run()
    at.multiselect(key="f_countries").set_value(["France"]).run()
    expected = ("Custom dates", FRANCE_RANGE, ["France"])
    assert _chosen(at) == expected

    for view in (via, "executive", via, "countries", "products"):
        _go(at, view)
        assert _chosen(at) == expected
        if view not in ("customers", "quality", "home"):
            assert at.selectbox(key="f_preset").value == "Custom dates"
            assert tuple(at.date_input(key="f_custom").value) == FRANCE_RANGE
            assert at.multiselect(key="f_countries").value == ["France"]
            assert any("15 Mar 2011 to 10 Jun 2011" in m.value for m in at.markdown)


def test_half_picked_date_range_keeps_the_last_complete_range():
    at = _go(_app(), "executive")
    at.selectbox(key="f_preset").set_value("Custom dates").run()
    at.date_input(key="f_custom").set_value(FRANCE_RANGE).run()
    at.date_input(key="f_custom").set_value((dt.date(2011, 1, 5),)).run()
    assert any("15 Mar 2011 to 10 Jun 2011" in m.value for m in at.markdown)
    assert tuple(at.date_input(key="f_custom").value) == (dt.date(2011, 1, 5),)  # still picking
    _go(at, "sales")
    assert tuple(at.date_input(key="f_custom").value) == FRANCE_RANGE


def test_home_numbers_with_an_empty_selection():
    at = _run("home.py", setup=_empty_setup)
    assert sum("No sales in the current selection" in m.value for m in at.markdown) == 4
