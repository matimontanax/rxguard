import json

from rxguard.exports import (
    create_audit_jsonl_export,
    export_candidates_csv,
    export_full_json,
    export_review_history_csv,
    export_verification_report_csv,
)
from rxguard.review_workflow import append_review_event, make_review_event, load_review_events, verify_review_files


CANDIDATE = {
    "candidate_id": "C-1",
    "listed_name": "LISDEKSAMFETAMINA",
    "rpl_exact_aliases": ["Lisdexamfetamini dimesylas"],
    "group": "II-P",
    "list_item": "82",
    "status": "candidate_requires_expert_review",
}
PRODUCTS = [{
    "product_id": "P-1",
    "name": "Elvanse",
    "common_name": "Lisdexamfetamini dimesylas",
    "active_ingredient": "Lisdexamfetamini dimesylas 50 mg",
}]


def make_event():
    return make_review_event(
        candidate=CANDIDATE,
        product_ids=["P-1"],
        reviewer_code="TEST-FARM-01",
        reviewer_role="pharmacist",
        organisation="",
        outcome="needs_more_evidence",
        sources_checked=["legal_list"],
        review_notes="Wymaga dodatkowego potwierdzenia źródła urzędowego.",
        mapping_version="0.2",
        source_snapshot_date="2026-11-27",
    )


def test_export_reports_include_candidate_and_reasons(tmp_path):
    log = tmp_path / "events.jsonl"
    append_review_event(log, make_event())
    events = load_review_events(log)

    candidates_csv = export_candidates_csv([CANDIDATE], PRODUCTS, events)
    verification_csv = export_verification_report_csv([CANDIDATE], PRODUCTS, events)
    history_csv = export_review_history_csv(events)

    assert "candidate_id" in candidates_csv
    assert "C-1" in candidates_csv
    assert "Brak źródeł" in verification_csv
    assert "TEST-FARM-01" in history_csv
    assert "needs_more_evidence" in history_csv


def test_json_export_includes_source_and_review_data():
    data = json.loads(export_full_json(
        products=PRODUCTS,
        candidates=[CANDIDATE],
        events=[],
        metadata={"source_snapshot_date": "2026-11-27"},
        rules={"rules": []},
        legal_sources={"sources": []},
    ))

    assert data["rpl_human_products"] == PRODUCTS
    assert data["mapping_candidates"] == [CANDIDATE]
    assert "prototype_notice" in data


def test_jsonl_export_integrity_manifest_matches_bytes(tmp_path):
    log = tmp_path / "events.jsonl"
    append_review_event(log, make_event())
    events = load_review_events(log)
    report = verify_review_files(log)

    exported = create_audit_jsonl_export(events, report)
    reread = [json.loads(line) for line in exported["content"].splitlines() if line.strip()]

    assert exported["manifest"]["integrity_after_export"] is True
    assert len(reread) == 1
    assert exported["manifest"]["sha256_of_exported_jsonl"]
    assert report["checkpoint_valid"] is True
