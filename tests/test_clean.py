from ecommerce_sql_analytics.clean import build_sales


def test_overlap_removed_but_genuine_repeats_kept(synthetic_sheets):
    result = build_sales(synthetic_sheets)
    # Line 1001 appears twice in sheet 1 and once in sheet 2: the sheet-2 copy is the overlap.
    assert result.report["overlap_rows_removed"] == 1
    assert result.report["exact_repeats_within_sheets_kept"] == 1
    lines_1001 = result.sales[result.sales["invoice_no"] == "1001"]
    assert len(lines_1001) == 2


def test_exclusion_rules_and_reasons(synthetic_sheets):
    result = build_sales(synthetic_sheets)
    reasons = dict(
        zip(result.excluded["invoice_no"], result.excluded["exclusion_reason"], strict=True)
    )
    assert reasons == {
        "1004": "non_product_code",
        "1005": "non_positive_price",
        "1006": "quantity_outlier",
    }


def test_returns_and_missing_customers_are_flagged_not_dropped(synthetic_sheets):
    result = build_sales(synthetic_sheets)
    cancel = result.sales[result.sales["invoice_no"] == "C1003"].iloc[0]
    assert bool(cancel["is_return"]) and bool(cancel["is_cancellation"])
    assert cancel["line_amount"] == -10.0
    missing = result.sales[result.sales["invoice_no"] == "1007"].iloc[0]
    assert bool(missing["is_missing_customer"]) is True


def test_source_revenue_reconciles_to_kept_plus_excluded(synthetic_sheets):
    result = build_sales(synthetic_sheets)
    report = result.report
    assert abs(
        report["source_revenue"] - report["kept_revenue"] - report["excluded_revenue"]
    ) < 0.01
    assert report["kept_rows"] + report["excluded_rows"] == report["source_rows"]
