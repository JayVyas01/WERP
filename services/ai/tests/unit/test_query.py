from ai_service.query import match_menu_query, validate_sql_safety


def test_monthly_spend_matches_menu():
    result = match_menu_query("monthly spend")
    assert result is not None
    assert result.query_type == "monthly_spend"
    assert result.method == "menu"


def test_top_suppliers_matches_menu():
    result = match_menu_query("top suppliers")
    assert result is not None
    assert result.query_type == "top_suppliers"


def test_freetext_returns_none():
    result = match_menu_query("something completely random that never matches")
    assert result is None


def test_safe_select_passes():
    assert validate_sql_safety("SELECT * FROM invoices WHERE business_id = $1") is True


def test_drop_table_fails():
    assert validate_sql_safety("DROP TABLE invoices") is False


def test_delete_fails():
    assert validate_sql_safety("DELETE FROM invoices") is False


def test_no_business_id_fails():
    assert validate_sql_safety("SELECT * FROM invoices") is False


def test_menu_numbers_map_to_the_numbered_menu_queries():
    expected = ["monthly_spend", "top_suppliers", "gst_liability", "inventory_status",
                "invoice_history"]
    assert [match_menu_query(str(n)).query_type for n in range(1, 6)] == expected
