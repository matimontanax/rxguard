import json

import pytest

from rxguard.exports import create_audit_jsonl_export
from rxguard.review_workflow import (
    _calculate_hash,
    append_review_event,
    load_review_events,
    make_review_event,
    verify_review_files,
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


def payload(outcome="supports_candidate", *, event_id=None):
    event = make_review_event(
        candidate=CANDIDATE,
        product_ids=["100494452"],
        reviewer_code="TEST-FARM-01",
        reviewer_role="pharmacist",
        organisation="TEST – środowisko demonstracyjne",
        outcome=outcome,
        sources_checked=["rpl_record", "legal_list"],
        review_notes="Testowa rekomendacja z uzasadnieniem wystarczającej długości.",
        mapping_version="0.2",
        source_snapshot_date="2026-11-27",
    )
    if event_id:
        event["event_id"] = event_id
    return event


def test_checkpoint_detects_tail_deletion(tmp_path):
    path = tmp_path / "review.jsonl"
    first = append_review_event(path, payload())
    append_review_event(path, payload("needs_more_evidence"))
    path.write_text(json.dumps(first, ensure_ascii=False) + "\n", encoding="utf-8")

    result = verify_review_files(path)

    assert result["valid"] is False
    assert result["checkpoint_present"] is True
    assert "kontroln" in result["reason"].lower()


def test_required_checkpoint_file_deletion_is_detected(tmp_path):
    path = tmp_path / "review.jsonl"
    append_review_event(path, payload())
    path.with_name("review_integrity_policy.json").write_text(
        json.dumps({"schema_version": 1, "checkpoint_required": True}),
        encoding="utf-8",
    )
    path.with_name("review.jsonl.head.json").unlink()

    report = verify_review_files(path)

    assert report["valid"] is False
    assert "brakuje wymaganego punktu" in report["reason"].lower()


def test_v08_journal_without_checkpoint_is_readable_and_bootstrapped(tmp_path):
    path = tmp_path / "review.jsonl"
    legacy = payload()
    legacy.pop("evidence_ids", None)
    legacy["event_hash"] = _calculate_hash(legacy)
    path.write_text(json.dumps(legacy, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    path.with_name("review_integrity_policy.json").write_text(
        json.dumps({"schema_version": 1, "checkpoint_required": True}),
        encoding="utf-8",
    )

    before = verify_review_files(path)
    assert before["valid"] is True
    assert before["legacy_unanchored"] is True
    second = append_review_event(path, payload("needs_more_evidence"))
    after = verify_review_files(path)

    assert second["previous_event_hash"] == legacy["event_hash"]
    assert after["valid"] is True
    assert after["checkpoint_valid"] is True
    assert after["event_count"] == 2


def test_append_refuses_to_extend_a_truncated_log(tmp_path):
    path = tmp_path / "review.jsonl"
    first = append_review_event(path, payload())
    append_review_event(path, payload("needs_more_evidence"))
    path.write_text(json.dumps(first, ensure_ascii=False) + "\n", encoding="utf-8")
    original = path.read_bytes()

    with pytest.raises(ValueError, match="niespójny"):
        append_review_event(path, payload("does_not_support_candidate"))

    assert path.read_bytes() == original


def test_duplicate_event_id_is_rejected_without_changing_history(tmp_path):
    path = tmp_path / "review.jsonl"
    first = append_review_event(path, payload(event_id="event-fixed"))
    original = path.read_bytes()

    with pytest.raises(ValueError, match="event_id"):
        append_review_event(path, payload("needs_more_evidence", event_id="event-fixed"))

    assert path.read_bytes() == original
    assert verify_review_log(load_review_events(path))["valid"] is True
    assert first["event_id"] == "event-fixed"


def test_exported_jsonl_is_reparsed_and_chain_verified(tmp_path):
    path = tmp_path / "review.jsonl"
    append_review_event(path, payload())
    append_review_event(path, payload("needs_more_evidence"))
    events = load_review_events(path)

    export = create_audit_jsonl_export(events, verify_review_files(path))
    reread = [json.loads(line) for line in export["content"].splitlines() if line.strip()]

    assert export["manifest"]["integrity_after_export"] is True
    assert export["manifest"]["event_count"] == 2
    assert verify_review_log(reread)["valid"] is True


def test_optional_available_evidence_list_is_validated():
    with pytest.raises(ValueError, match="spoza bieżącej listy"):
        make_review_event(
            candidate=CANDIDATE,
            product_ids=[],
            reviewer_code="TEST-FARM-01",
            reviewer_role="pharmacist",
            organisation="",
            outcome="supports_candidate",
            sources_checked=["rpl_record"],
            review_notes="Uzasadnienie testowe o wymaganej długości znaków.",
            mapping_version="0.2",
            source_snapshot_date="2026-11-27",
            evidence_ids=["unknown-evidence"],
            available_evidence_ids=["known-evidence"],
        )


def test_journal_rejects_approval_events_and_activated_recommendations(tmp_path):
    path = tmp_path / "review.jsonl"
    approval = payload()
    approval["event_type"] = "mapping_approved"
    with pytest.raises(ValueError, match="tylko rekomendacje"):
        append_review_event(path, approval)

    activated = payload()
    activated["production_activation"] = True
    with pytest.raises(ValueError, match="nie może zatwierdzić"):
        append_review_event(path, activated)

    assert load_review_events(path) == []
