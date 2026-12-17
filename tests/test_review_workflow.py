import json
from pathlib import Path

import pytest

from rxguard.review_workflow import (
    append_review_event,
    load_review_events,
    make_review_event,
    verify_review_log,
)


CANDIDATE = {
    "candidate_id": "SUB-II-P-0001",
    "rpl_exact_aliases": ["Lisdexamfetamini dimesylas"],
    "listed_name": "LISDEKSAMFETAMINA",
    "group": "II-P",
    "list_item": "82",
    "legal_reference": "Dz.U. 2026 poz. 1419, poz. 82",
}


def payload(outcome="supports_candidate"):
    return make_review_event(
        candidate=CANDIDATE,
        product_ids=["100494477", "100494445", "100494484", "100494452", "100494491", "100494460"],
        reviewer_code="TEST-FARM-01",
        reviewer_role="pharmacist",
        organisation="TEST – środowisko demonstracyjne",
        outcome=outcome,
        sources_checked=["rpl_record", "legal_list", "chemical_identity", "group_note", "test_variants"],
        review_notes="Przykładowa rekomendacja testowa; wymaga niezależnego uwierzytelnienia eksperta.",
        mapping_version="0.2",
        source_snapshot_date="2026-11-27",
    )


def test_append_and_verify_single_event(tmp_path):
    log_path = tmp_path / "review.jsonl"
    event = append_review_event(log_path, payload())
    events = load_review_events(log_path)
    result = verify_review_log(events)
    assert len(events) == 1
    assert result["valid"] is True
    assert event["production_activation"] is False
    assert event["decision_effect"] == "recommendation_only_mapping_status_unchanged"


def test_hash_chain_links_multiple_events(tmp_path):
    log_path = tmp_path / "review.jsonl"
    first = append_review_event(log_path, payload())
    second = append_review_event(log_path, payload("needs_more_evidence"))
    assert second["previous_event_hash"] == first["event_hash"]
    assert verify_review_log(load_review_events(log_path))["valid"] is True


def test_tampering_is_detected(tmp_path):
    log_path = tmp_path / "review.jsonl"
    append_review_event(log_path, payload())
    lines = log_path.read_text(encoding="utf-8").splitlines()
    event = json.loads(lines[0])
    event["review_notes"] = "Zmieniona treść po zapisaniu"
    log_path.write_text(json.dumps(event, ensure_ascii=False) + "\n", encoding="utf-8")
    result = verify_review_log(load_review_events(log_path))
    assert result["valid"] is False
    assert result["problem_event"] == 1


def test_invalid_outcome_is_rejected():
    with pytest.raises(ValueError):
        payload("approved")


def test_reviewer_code_and_review_notes_are_required():
    with pytest.raises(ValueError):
        make_review_event(
            candidate=CANDIDATE,
            product_ids=[],
            reviewer_code="",
            reviewer_role="pharmacist",
            organisation="",
            outcome="supports_candidate",
            sources_checked=["rpl_record"],
            review_notes="Wystarczająco długa notatka testowa.",
            mapping_version="0.2",
            source_snapshot_date="2026-11-27",
        )


def test_empty_log_is_valid(tmp_path):
    log_path = tmp_path / "empty.jsonl"
    assert verify_review_log(load_review_events(log_path))["valid"] is True
