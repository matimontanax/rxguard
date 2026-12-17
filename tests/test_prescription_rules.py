from rxguard.prescription_rules import (
    evaluate_controlled_prescription,
    STATUS_PRELIMINARY,
    STATUS_POTENTIAL,
    STATUS_REVIEW,
    STATUS_NA,
)


def base_data(**overrides):
    data = {
        "controlled_scope": "yes",
        "amount_basis": "total",
        "prescription_form": "electronic",
        "amount_written_in_words": False,
        "special_preparations_count": 1,
        "other_products_count": 0,
        "controlled_group": "II-P",
        "dosage_present": True,
        "estimated_days": 30,
    }
    data.update(overrides)
    return data


def by_id(results, rule_id):
    return next(item for item in results if item["rule_id"] == rule_id)


def test_total_quantity_satisfies_one_alternative_of_section_6_1():
    result = by_id(evaluate_controlled_prescription(base_data()), "RPSY-006-001")
    assert result["status"] == STATUS_PRELIMINARY
    assert "nazwy substancji bezpośrednio obok ilości" in result["explanation"]


def test_units_and_dose_alternative_is_accepted():
    result = by_id(evaluate_controlled_prescription(base_data(amount_basis="units_and_dose")), "RPSY-006-001")
    assert result["status"] == STATUS_PRELIMINARY


def test_missing_both_quantity_forms_is_flagged():
    result = by_id(evaluate_controlled_prescription(base_data(amount_basis="missing")), "RPSY-006-001")
    assert result["status"] == STATUS_POTENTIAL


def test_unknown_quantity_is_review_not_error():
    result = by_id(evaluate_controlled_prescription(base_data(amount_basis="unknown")), "RPSY-006-001")
    assert result["status"] == STATUS_REVIEW


def test_paper_prescription_requires_words_in_demo_rule():
    result = by_id(evaluate_controlled_prescription(base_data(prescription_form="paper")), "RPSY-006-001")
    assert result["status"] == STATUS_POTENTIAL


def test_one_special_preparation_and_no_other_products():
    result = by_id(evaluate_controlled_prescription(base_data()), "RPSY-006-002")
    assert result["status"] == STATUS_PRELIMINARY


def test_other_products_trigger_potential_noncompliance():
    result = by_id(evaluate_controlled_prescription(base_data(other_products_count=1)), "RPSY-006-002")
    assert result["status"] == STATUS_POTENTIAL


def test_dosage_required_for_group_ii_p():
    result = by_id(evaluate_controlled_prescription(base_data(dosage_present=False)), "RPSY-007-003")
    assert result["status"] == STATUS_POTENTIAL


def test_dosage_rule_not_applicable_to_other_group():
    result = by_id(evaluate_controlled_prescription(base_data(controlled_group="other")), "RPSY-007-003")
    assert result["status"] == STATUS_NA


def test_90_days_passes_and_91_days_is_flagged():
    pass_result = by_id(evaluate_controlled_prescription(base_data(estimated_days=90)), "RPSY-007-001")
    fail_result = by_id(evaluate_controlled_prescription(base_data(estimated_days=91)), "RPSY-007-001")
    assert pass_result["status"] == STATUS_PRELIMINARY
    assert fail_result["status"] == STATUS_POTENTIAL


def test_conflicting_scope_and_group_requires_review():
    result = by_id(evaluate_controlled_prescription(base_data(controlled_scope="no")), "RPSY-007-001")
    assert result["status"] == STATUS_REVIEW
