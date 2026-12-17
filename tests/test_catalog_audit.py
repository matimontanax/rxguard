from rxguard.catalog_audit import summarize_catalog


def test_summarize_catalog_counts_missing_fields_and_duplicates():
    products = [
        {"product_id": "A", "name": "Produkt A", "active_ingredient": "Substancja"},
        {"product_id": "A", "name": "Produkt B", "active_ingredient": ""},
        {"product_id": "C", "name": "Produkt C", "active_ingredient": "Substancja"},
    ]
    result = summarize_catalog(products)
    assert result["total_records"] == 3
    assert result["duplicate_product_ids"] == ["A"]
    fields = {row["field"]: row for row in result["fields"]}
    assert fields["name"]["present"] == 3
    assert fields["active_ingredient"]["missing"] == 1
    assert result["missing_by_field"]["active_ingredient"] == ["A"]


def test_empty_catalog_is_safe():
    result = summarize_catalog([])
    assert result["total_records"] == 0
    assert result["fields"][0]["completeness_pct"] == 0.0
