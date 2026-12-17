from pathlib import Path
import json

from rxguard.rule_registry import load_rule_registry, get_status_counts


def test_v06_legal_rules_are_in_review_not_approved():
    base = Path(__file__).resolve().parents[1]
    registry = load_rule_registry(base / "data" / "rules_registry.json")
    counts = get_status_counts(registry)
    assert len(registry["rules"]) == 4
    assert counts["in_review"] == 4
    assert counts["approved"] == 0


def test_legal_sources_include_near_future_changes():
    base = Path(__file__).resolve().parents[1]
    sources = json.loads((base / "data" / "legal_sources.json").read_text(encoding="utf-8"))
    source_ids = {item["source_id"] for item in sources["sources"]}
    assert "PL-PHARMACY-LAW-AMENDMENT-2026-1518" in source_ids
    assert "PL-RX-PSY-AMENDMENT-2026-1516" in source_ids
