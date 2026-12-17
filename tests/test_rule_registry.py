import json
import pytest

from rxguard.rule_registry import load_rule_registry, validate_rule_registry, get_status_counts


def test_empty_registry_loads(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps({"rules": []}), encoding="utf-8")
    registry = load_rule_registry(path)
    assert registry["rules"] == []
    assert get_status_counts(registry)["approved"] == 0


def test_approved_rule_requires_evidence_and_review():
    rule = {
        "rule_id": "RX-001",
        "title": "Test rule",
        "description": "Test only",
        "category": "formal",
        "status": "approved",
        "scope": "Test scope",
        "legal_basis": "Art. X",
        "source_url": "https://example.test/source",
        "valid_from": "2026-01-01",
        "valid_to": None,
        "reviewed_by": "Ekspert testowy",
        "reviewed_at": "2026-01-02",
        "test_case_ids": ["T-001"],
        "owner": "Owner",
        "notes": "Test",
    }
    validate_rule_registry({"rules": [rule]})

    rule["source_url"] = ""
    with pytest.raises(ValueError):
        validate_rule_registry({"rules": [rule]})


def test_duplicate_rule_ids_are_rejected():
    rule = {
        "rule_id": "RX-001", "title": "Test", "description": "Test",
        "category": "formal", "status": "draft", "scope": "Test",
        "legal_basis": "", "source_url": "", "valid_from": "",
        "valid_to": None, "reviewed_by": "", "reviewed_at": "",
        "test_case_ids": [], "owner": "", "notes": "",
    }
    with pytest.raises(ValueError, match="Powtórzony"):
        validate_rule_registry({"rules": [rule, dict(rule)]})
