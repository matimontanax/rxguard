"""Read-only library of synthetic cases for checking the demo rule evaluator.

Case outcomes report whether the current implementation matches its fixture.
They do not verify the legal interpretation or approve a prescription.
"""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
from typing import Any

from .prescription_rules import (
    STATUS_NA,
    STATUS_POTENTIAL,
    STATUS_PRELIMINARY,
    STATUS_REVIEW,
    evaluate_controlled_prescription,
)

ALLOWED_STATUSES = {STATUS_NA, STATUS_POTENTIAL, STATUS_PRELIMINARY, STATUS_REVIEW}
CASE_FIELDS = {
    "case_id", "rule_id", "title", "synthetic_only", "rules_registry_version",
    "law_snapshot_date", "expected_status", "inputs",
}
INPUT_FIELDS = {
    "controlled_scope", "amount_basis", "prescription_form", "amount_written_in_words",
    "special_preparations_count", "other_products_count", "controlled_group",
    "dosage_present", "estimated_days",
}
INPUT_ENUMS = {
    "controlled_scope": {"unknown", "yes", "no"},
    "amount_basis": {"unknown", "total", "units_and_dose", "missing"},
    "prescription_form": {"electronic", "paper"},
    "controlled_group": {"unknown", "I-N", "II-P", "other"},
}
STATUS_LABELS = {
    STATUS_PRELIMINARY: "Wynik wstępny",
    STATUS_POTENTIAL: "Potencjalna niezgodność w danych testowych",
    STATUS_REVIEW: "Wymaga weryfikacji",
    STATUS_NA: "Poza zakresem testowanej reguły",
}


def _require_text(value: Any, field: str, *, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"Pole {field} musi być niepustym tekstem do {maximum} znaków.")
    if any(ord(char) < 32 for char in value):
        raise ValueError(f"Pole {field} zawiera niedozwolone znaki sterujące.")
    return value.strip()


def _validate_inputs(inputs: Any, case_id: str) -> None:
    if not isinstance(inputs, dict):
        raise ValueError(f"Przypadek {case_id}: inputs musi być obiektem JSON.")
    if set(inputs) != INPUT_FIELDS:
        unknown = set(inputs) - INPUT_FIELDS
        missing = INPUT_FIELDS - set(inputs)
        detail = []
        if unknown:
            detail.append("niedozwolone pola: " + ", ".join(sorted(unknown)))
        if missing:
            detail.append("brakujące pola: " + ", ".join(sorted(missing)))
        raise ValueError(f"Przypadek {case_id}: niepoprawne dane wejściowe ({'; '.join(detail)}).")

    for field, allowed in INPUT_ENUMS.items():
        if not isinstance(inputs[field], str) or inputs[field] not in allowed:
            raise ValueError(f"Przypadek {case_id}: nieprawidłowa wartość pola {field}.")
    if type(inputs["amount_written_in_words"]) is not bool:
        raise ValueError(f"Przypadek {case_id}: amount_written_in_words musi być wartością logiczną.")
    if inputs["dosage_present"] is not None and type(inputs["dosage_present"]) is not bool:
        raise ValueError(f"Przypadek {case_id}: dosage_present musi być true, false albo null.")

    for field, maximum in (("special_preparations_count", 10), ("other_products_count", 20)):
        value = inputs[field]
        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError(f"Przypadek {case_id}: {field} musi być liczbą całkowitą z zakresu 0–{maximum}.")
    days = inputs["estimated_days"]
    if days is not None and (type(days) is not int or not 0 <= days <= 365):
        raise ValueError(f"Przypadek {case_id}: estimated_days musi być null albo liczbą całkowitą 0–365.")


def validate_case_library(library: dict[str, Any], rule_registry: dict[str, Any]) -> None:
    """Validate the case schema and ensure every registered case ID exists once."""
    if not isinstance(library, dict):
        raise ValueError("Biblioteka przypadków musi być obiektem JSON.")
    if set(library) != {"schema_version", "library_version", "data_classification", "cases"}:
        raise ValueError("Biblioteka przypadków ma nieznane albo brakujące pola.")
    if type(library.get("schema_version")) is not int or library["schema_version"] != 1:
        raise ValueError("Nieobsługiwana wersja schematu biblioteki przypadków.")
    _require_text(library.get("library_version"), "library_version", maximum=40)
    if library.get("data_classification") != "synthetic_only":
        raise ValueError("Biblioteka może zawierać wyłącznie przypadki syntetyczne.")
    if not isinstance(library.get("cases"), list):
        raise ValueError("Pole cases musi być listą.")
    if not isinstance(rule_registry, dict) or not isinstance(rule_registry.get("rules"), list):
        raise ValueError("Rejestr reguł ma nieprawidłowy format.")

    registry_version = str(rule_registry.get("registry_version", ""))
    rules_by_id: dict[str, dict[str, Any]] = {}
    registry_case_ids: dict[str, str] = {}
    for rule in rule_registry["rules"]:
        if not isinstance(rule, dict):
            raise ValueError("Rejestr zawiera nieprawidłowy wpis reguły.")
        rule_id = _require_text(rule.get("rule_id"), "rule_id", maximum=80)
        if rule_id in rules_by_id:
            raise ValueError(f"Powtórzony identyfikator reguły: {rule_id}.")
        rules_by_id[rule_id] = rule
        case_ids = rule.get("test_case_ids")
        if not isinstance(case_ids, list):
            raise ValueError(f"Reguła {rule_id}: test_case_ids musi być listą.")
        for case_id in case_ids:
            if not isinstance(case_id, str) or not case_id.strip():
                raise ValueError(f"Reguła {rule_id}: znaleziono nieprawidłowy identyfikator przypadku.")
            if case_id in registry_case_ids:
                raise ValueError(f"Identyfikator przypadku {case_id} jest przypisany do więcej niż jednej reguły.")
            registry_case_ids[case_id] = rule_id

    seen: set[str] = set()
    for index, case in enumerate(library["cases"], start=1):
        if not isinstance(case, dict) or set(case) != CASE_FIELDS:
            raise ValueError(f"Przypadek nr {index} ma nieznane albo brakujące pola.")
        case_id = _require_text(case.get("case_id"), "case_id", maximum=80)
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{2,79}", case_id):
            raise ValueError(f"Przypadek {case_id}: nieprawidłowy format identyfikatora.")
        if case_id in seen:
            raise ValueError(f"Powtórzony identyfikator przypadku: {case_id}.")
        seen.add(case_id)

        rule_id = _require_text(case.get("rule_id"), "rule_id", maximum=80)
        if rule_id not in rules_by_id:
            raise ValueError(f"Przypadek {case_id}: nieznana reguła {rule_id}.")
        if registry_case_ids.get(case_id) != rule_id:
            raise ValueError(f"Przypadek {case_id}: brak zgodnego powiązania w test_case_ids reguły.")
        if case.get("synthetic_only") is not True:
            raise ValueError(f"Przypadek {case_id}: wymagane jest synthetic_only=true.")
        title = _require_text(case.get("title"), "title", maximum=180)
        del title
        if str(case.get("rules_registry_version", "")) != registry_version:
            raise ValueError(f"Przypadek {case_id}: wersja rejestru reguł nie zgadza się z bieżącą.")
        snapshot = case.get("law_snapshot_date")
        if not isinstance(snapshot, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", snapshot):
            raise ValueError(f"Przypadek {case_id}: law_snapshot_date musi mieć format RRRR-MM-DD.")
        try:
            date.fromisoformat(snapshot)
        except ValueError as exc:
            raise ValueError(f"Przypadek {case_id}: law_snapshot_date nie jest poprawną datą.") from exc
        if not isinstance(case.get("expected_status"), str) or case["expected_status"] not in ALLOWED_STATUSES:
            raise ValueError(f"Przypadek {case_id}: nieobsługiwany oczekiwany status.")
        _validate_inputs(case.get("inputs"), case_id)

    missing_ids = set(registry_case_ids) - seen
    if missing_ids:
        raise ValueError("Brak przypadków wskazanych przez rejestr reguł: " + ", ".join(sorted(missing_ids)) + ".")
    extra_ids = seen - set(registry_case_ids)
    if extra_ids:
        raise ValueError("Przypadki nie są przypisane w rejestrze reguł: " + ", ".join(sorted(extra_ids)) + ".")


def load_case_library(path: str | Path, rule_registry: dict[str, Any]) -> dict[str, Any]:
    """Load and validate a static synthetic case library."""
    source = Path(path)
    if source.is_symlink() or source.is_dir():
        raise ValueError("Ścieżka biblioteki przypadków musi wskazywać zwykły plik.")
    with source.open("r", encoding="utf-8") as handle:
        library = json.load(handle)
    validate_case_library(library, rule_registry)
    return library


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    """Compare one synthetic fixture with the current evaluator implementation."""
    matches = [result for result in evaluate_controlled_prescription(case["inputs"]) if result["rule_id"] == case["rule_id"]]
    if len(matches) != 1:
        raise ValueError(f"Evaluator nie zwrócił dokładnie jednego wyniku dla reguły {case['rule_id']}.")
    actual = matches[0]
    return {
        "case_id": case["case_id"],
        "rule_id": case["rule_id"],
        "title": case["title"],
        "expected_status": case["expected_status"],
        "actual_status": actual["status"],
        "passed": actual["status"] == case["expected_status"],
        "explanation": actual["explanation"],
        "legal_basis": actual["legal_basis"],
    }


def run_case_suite(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Run fixtures without changing rules, mappings, or review history."""
    results = [run_case(case) for case in cases]
    passed = sum(result["passed"] for result in results)
    return {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, "Nieznany status")
