from pathlib import Path

import pytest

from rxguard.rpl_catalog import load_products, normalize_text, search_products

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "rpl_human_products.json"
DEMO_DATA = ROOT / "data" / "demo_products.json"


@pytest.mark.skipif(not DATA.is_file(), reason="Lokalna migawka RPL nie jest częścią repozytorium publicznego.")
def test_catalog_loads_human_products_only():
    products = load_products(DATA)
    assert len(products) == 20395
    assert all(p["product_type"] == "Ludzki" for p in products)
    assert len({p["product_id"] for p in products}) == len(products)


def test_demo_search_returns_all_fictional_alpha_variants():
    products = load_products(DEMO_DATA)
    results = search_products(products, "RXGUARD-PRODUKT-DEMO-ALFA")
    assert len(results) == 3
    strengths = {p["strength"] for p in results}
    assert strengths == {"10 jednostek demo", "20 jednostek demo", "30 jednostek demo"}


def test_search_by_active_ingredient():
    products = load_products(DEMO_DATA)
    results = search_products(products, "SUBSTANCJA-DEMO-ALFA-FIKCYJNA")
    assert len(results) == 3
    assert all("SUBSTANCJA-DEMO-ALFA-FIKCYJNA" in p["active_ingredient"] for p in results)


def test_search_is_case_and_diacritic_insensitive():
    assert normalize_text("ŻÓŁĆ Elvanse") == "zolc elvanse"
    products = load_products(DEMO_DATA)
    assert search_products(products, "RXGUARD-PRODUKT-DEMO-ALFA")


def test_empty_query_returns_no_results():
    products = load_products(DEMO_DATA)
    assert search_products(products, "   ") == []


def test_limit_is_respected():
    products = load_products(DEMO_DATA)
    results = search_products(products, "a", limit=7)
    assert len(results) <= 7


def test_search_filters_exact_strength_and_form():
    products = load_products(DEMO_DATA)
    results = search_products(
        products,
        "RXGUARD-PRODUKT-DEMO-ALFA",
        strength_filter="20 jednostek demo",
        dosage_form_filter="Postać demo A",
    )
    assert len(results) == 1
    assert results[0]["strength"] == "20 jednostek demo"


def test_search_combines_brand_and_strength_tokens():
    products = load_products(DEMO_DATA)
    results = search_products(products, "RXGUARD-PRODUKT-DEMO-ALFA 20 jednostek demo")
    assert len(results) == 1
    assert results[0]["strength"] == "20 jednostek demo"
