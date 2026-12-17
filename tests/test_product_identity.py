from pathlib import Path

from rxguard.product_identity import (
    exact_brand_variants,
    exact_common_name_group,
    identity_completeness,
    parse_package_entries,
    summarize_matches,
)
from rxguard.rpl_catalog import load_products, search_products

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "demo_products.json"


def test_demo_exact_brand_variants_are_three_fictional_records():
    products = load_products(DATA)
    alpha = search_products(products, "RXGUARD-PRODUKT-DEMO-ALFA")
    assert len(alpha) == 3
    group = exact_brand_variants(products, alpha[0])
    assert group["total"] == 3
    assert {p["strength"] for p in group["records"]} == {
        "10 jednostek demo", "20 jednostek demo", "30 jednostek demo",
    }
    assert group["distinct_common_names"] == ["SUBSTANCJA-DEMO-ALFA-FIKCYJNA"]


def test_common_name_group_is_exact_text_only():
    products = load_products(DATA)
    selected = next(p for p in products if p["name"] == "RXGUARD-PRODUKT-DEMO-ALFA" and p["strength"] == "20 jednostek demo")
    group = exact_common_name_group(products, selected)
    assert group["groupable"] is True
    assert group["total"] == 3
    assert all(p["common_name"] == "SUBSTANCJA-DEMO-ALFA-FIKCYJNA" for p in group["records"])


def test_generic_common_name_is_not_used_for_chemical_grouping():
    products = load_products(DATA)
    selected = next(p for p in products if p.get("common_name") == "Produkt złożony")
    group = exact_common_name_group(products, selected)
    assert group["groupable"] is False


def test_identity_completeness_marks_missing_fields():
    report = identity_completeness({"product_id": "X", "name": "Produkt"})
    assert report["present"] == 2
    assert "Zapis substancji czynnej z RPL" in report["missing"]
    assert report["complete"] is False


def test_package_parser_preserves_raw_header_and_description():
    parsed = parse_package_entries("12345678901234 ¦ Rp ¦ 123\n30 tabl.\n98765432109876 ¦ Rp ¦ 124\n60 tabl.")
    assert parsed["count"] == 2
    assert parsed["entries"][0]["header_segments"] == ["12345678901234", "Rp", "123"]
    assert parsed["entries"][0]["description"] == "30 tabl."
    assert parsed["orphan_lines"] == []


def test_search_summary_reports_missing_ingredient_and_variants():
    summary = summarize_matches([
        {"common_name": "Substancja A", "strength": "10 mg", "dosage_form": "Tabletki", "active_ingredient": "Substancja A 10 mg"},
        {"common_name": "Substancja B", "strength": "20 mg", "dosage_form": "Kapsułki", "active_ingredient": ""},
    ])
    assert summary["distinct_common_names"] == 2
    assert summary["distinct_strengths"] == 2
    assert summary["distinct_dosage_forms"] == 2
    assert summary["missing_active_ingredient"] == 1
