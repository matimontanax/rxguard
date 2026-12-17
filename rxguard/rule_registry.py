"""Governed registry for future RxGuard validation rules.

No legal rules are bundled as approved. A rule cannot be approved without a
source, a named expert reviewer, a review date and at least one test case.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ALLOWED_STATUSES = {"draft", "in_review", "approved", "suspended", "retired"}
REQUIRED_FIELDS = {
    "rule_id", "title", "description", "category", "status", "scope",
    "legal_basis", "source_url", "valid_from", "valid_to", "reviewed_by",
    "reviewed_at", "test_case_ids", "owner", "notes",
}


def load_rule_registry(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    with source.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ValueError("Rejestr reguł ma nieprawidłowy format.")
    validate_rule_registry(data)
    return data


def validate_rule_registry(registry: dict[str, Any]) -> None:
    rules = registry.get("rules")
    if not isinstance(rules, list):
        raise ValueError("Pole 'rules' musi być listą.")

    seen: set[str] = set()
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError(f"Reguła nr {index + 1} nie jest obiektem.")
        missing = REQUIRED_FIELDS - set(rule)
        if missing:
            raise ValueError(f"Regule nr {index + 1} brakuje pól: {', '.join(sorted(missing))}.")
        rule_id = str(rule["rule_id"]).strip()
        if not rule_id:
            raise ValueError(f"Reguła nr {index + 1} nie ma identyfikatora.")
        if rule_id in seen:
            raise ValueError(f"Powtórzony identyfikator reguły: {rule_id}.")
        seen.add(rule_id)
        status = rule["status"]
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Nieznany status reguły {rule_id}: {status}.")
        if not isinstance(rule["test_case_ids"], list):
            raise ValueError(f"Pole test_case_ids reguły {rule_id} musi być listą.")
        if status == "approved":
            approval_fields = ["legal_basis", "source_url", "reviewed_by", "reviewed_at"]
            empty = [name for name in approval_fields if not str(rule.get(name, "")).strip()]
            if empty or not rule["test_case_ids"]:
                raise ValueError(
                    f"Reguła {rule_id} nie może mieć statusu approved: "
                    "wymaga podstawy prawnej, źródła URL, eksperta, daty przeglądu i testów."
                )


def get_status_counts(registry: dict[str, Any]) -> dict[str, int]:
    counts = {status: 0 for status in sorted(ALLOWED_STATUSES)}
    for rule in registry.get("rules", []):
        status = str(rule.get("status", ""))
        if status in counts:
            counts[status] += 1
    return counts
