from pathlib import Path

import pytest

from rxguard.substance_mapping import (
    classify_product_substance,
    find_candidate_mapping,
    load_mapping_candidates,
    normalize_substance_label,
)

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "controlled_substance_mapping_candidates.json"
RPL_PATH = Path(__file__).resolve().parents[1] / "data" / "rpl_human_products.json"


def load_mapping():
    return load_mapping_candidates(DATA_PATH)


def test_lisdexamfetamine_exact_common_name_produces_pending_candidate():
    mapping = load_mapping()
    product = {
        "product_id": "100494452",
        "common_name": "Lisdexamfetamini dimesylas",
        "active_ingredient": "Lisdexamfetamini dimesylas 50 mg",
    }
    result = classify_product_substance(product, mapping)
    assert result["status"] == "candidate_found"
    assert len(result["matches"]) == 1
    match = result["matches"][0]
    assert match["group"] == "II-P"
    assert match["list_item"] == "82"
    assert match["status"] == "candidate_requires_expert_review"
    assert set(match["matched_fields"]) == {"common_name", "active_ingredient"}


def test_strength_suffix_is_removed_but_salt_name_is_preserved():
    assert normalize_substance_label("Lisdexamfetamini dimesylas 50 mg") == "lisdexamfetamini dimesylas"
    assert normalize_substance_label("Lisdexamfetamini") != normalize_substance_label("Lisdexamfetamini dimesylas")


def test_unrelated_product_is_unmapped_not_declared_uncontrolled():
    result = classify_product_substance(
        {"common_name": "Paracetamol", "active_ingredient": "Paracetamol 500 mg"},
        load_mapping(),
    )
    assert result["status"] == "unmapped"
    assert "Nie oznacza" in result["reason"]
    assert find_candidate_mapping({"common_name": "Paracetamol"}, load_mapping()) == []


def test_missing_ingredient_fields_are_unmapped_with_reason():
    result = classify_product_substance({"name": "Produkt bez składnika"}, load_mapping())
    assert result["status"] == "unmapped"
    assert "Brak nazwy" in result["reason"]


def test_no_fuzzy_substring_match():
    result = classify_product_substance(
        {"common_name": "Lisdexamfetamini dimesylas plus another component", "active_ingredient": "Other substance"},
        load_mapping(),
    )
    assert result["status"] == "unmapped"


def test_candidates_are_not_auto_approved():
    mapping = load_mapping()
    assert all(item["status"] != "approved" for item in mapping["candidates"])


@pytest.mark.skipif(not RPL_PATH.is_file(), reason="Lokalna migawka RPL nie jest częścią repozytorium publicznego.")
def test_all_elvanse_strength_variants_in_supplied_rpl_snapshot_map_to_same_candidate():
    from rxguard.rpl_catalog import load_products

    products = load_products(RPL_PATH)
    elvanse = [product for product in products if product.get("name") == "Elvanse"]
    assert len(elvanse) == 6
    mapping = load_mapping()
    for product in elvanse:
        result = classify_product_substance(product, mapping)
        assert result["status"] == "candidate_found"
        assert result["matches"][0]["group"] == "II-P"
        assert result["matches"][0]["status"] == "candidate_requires_expert_review"
