from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest

from rxguard.case_library import (
    load_case_library,
    run_case_suite,
    validate_case_library,
)
from rxguard.rule_registry import load_rule_registry


ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "data" / "rules_registry.json"
CASES_PATH = ROOT / "data" / "test_cases.json"


def read_library():
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


def test_library_materializes_every_registered_case_id():
    registry = load_rule_registry(RULES_PATH)
    library = load_case_library(CASES_PATH, registry)
    registered = {
        case_id
        for rule in registry["rules"]
        for case_id in rule["test_case_ids"]
    }

    assert len(library["cases"]) == 11
    assert {case["case_id"] for case in library["cases"]} == registered


def test_all_synthetic_cases_match_current_evaluator_expectations():
    registry = load_rule_registry(RULES_PATH)
    library = load_case_library(CASES_PATH, registry)

    summary = run_case_suite(library["cases"])

    assert summary["total"] == 11
    assert summary["passed"] == 11
    assert summary["failed"] == 0


def test_case_runner_does_not_change_rules_or_mapping_statuses():
    registry = load_rule_registry(RULES_PATH)
    library = load_case_library(CASES_PATH, registry)
    registry_before = deepcopy(registry)
    mapping_before = json.loads((ROOT / "data" / "controlled_substance_mapping_candidates.json").read_text(encoding="utf-8"))

    run_case_suite(library["cases"])

    registry_after = load_rule_registry(RULES_PATH)
    mapping_after = json.loads((ROOT / "data" / "controlled_substance_mapping_candidates.json").read_text(encoding="utf-8"))
    assert registry_after == registry_before
    assert mapping_after == mapping_before
    assert all(rule["status"] == "in_review" for rule in registry_after["rules"])
    assert all(item["status"] == "candidate_requires_expert_review" for item in mapping_after["candidates"])


def test_patient_shaped_fields_are_rejected():
    registry = load_rule_registry(RULES_PATH)
    library = read_library()
    library["cases"][0]["inputs"]["patient_name"] = "DANE TESTOWE"

    with pytest.raises(ValueError, match="niedozwolone pola"):
        validate_case_library(library, registry)


def test_non_synthetic_case_is_rejected():
    registry = load_rule_registry(RULES_PATH)
    library = read_library()
    library["cases"][0]["synthetic_only"] = False

    with pytest.raises(ValueError, match="synthetic_only=true"):
        validate_case_library(library, registry)


def test_unregistered_case_id_and_missing_case_are_rejected():
    registry = load_rule_registry(RULES_PATH)
    missing = read_library()
    missing["cases"].pop()
    with pytest.raises(ValueError, match="Brak przypadków wskazanych"):
        validate_case_library(missing, registry)

    extra = read_library()
    extra_case = deepcopy(extra["cases"][0])
    extra_case["case_id"] = "RPSY-T999-EXTRA"
    extra["cases"].append(extra_case)
    with pytest.raises(ValueError, match="brak zgodnego powiązania"):
        validate_case_library(extra, registry)


def test_duplicate_case_ids_are_rejected():
    registry = load_rule_registry(RULES_PATH)
    library = read_library()
    library["cases"].append(deepcopy(library["cases"][0]))

    with pytest.raises(ValueError, match="Powtórzony identyfikator przypadku"):
        validate_case_library(library, registry)


def test_boolean_and_numeric_inputs_require_exact_types():
    registry = load_rule_registry(RULES_PATH)
    library = read_library()
    library["cases"][0]["inputs"]["amount_written_in_words"] = "false"
    with pytest.raises(ValueError, match="wartością logiczną"):
        validate_case_library(library, registry)

    library = read_library()
    library["cases"][0]["inputs"]["estimated_days"] = 30.5
    with pytest.raises(ValueError, match="liczbą całkowitą"):
        validate_case_library(library, registry)


def test_cases_are_bound_to_the_exact_registry_version():
    registry = load_rule_registry(RULES_PATH)
    library = read_library()
    library["cases"][0]["rules_registry_version"] = "future"

    with pytest.raises(ValueError, match="wersja rejestru reguł"):
        validate_case_library(library, registry)
