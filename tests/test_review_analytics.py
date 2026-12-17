from rxguard.evidence_manager import save_evidence_source
from rxguard.review_analytics import build_candidate_rows, dashboard_metrics, filter_candidate_rows
from rxguard.review_workflow import append_review_event, load_review_events, make_review_event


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
    "strength": "50 mg",
}]


def test_dashboard_counts_review_state_and_missing_evidence():
    metrics = dashboard_metrics([CANDIDATE], [], PRODUCTS)
    assert metrics["all_candidates"] == 1
    assert metrics["pending_reviews"] == 1
    assert metrics["positive_recommendations"] == 0
    assert metrics["negative_recommendations"] == 0
    assert metrics["needs_more_evidence"] == 1
    assert metrics["candidate_rows"][0]["product_count"] == 1


def test_dashboard_counts_recommendations_and_reviewer_activity(tmp_path):
    log = tmp_path / "events.jsonl"
    official = save_evidence_source(
        log,
        candidate_id="C-1",
        document_name="Źródło urzędowe",
        url="https://example.gov.pl/act",
        access_date="2026-11-27",
        description="Oficjalny tekst do sprawdzenia pozycji wykazu.",
        source_type="official",
    )
    supporting = save_evidence_source(
        log,
        candidate_id="C-1",
        document_name="Opracowanie pomocnicze",
        url="https://example.edu.pl/paper",
        access_date="2026-11-27",
        description="Opracowanie pomocnicze do porównania terminologii.",
        source_type="supporting",
    )
    event = make_review_event(
        candidate=CANDIDATE,
        product_ids=["P-1"],
        reviewer_code="TEST-FARM-01",
        reviewer_role="pharmacist",
        organisation="",
        outcome="supports_candidate",
        sources_checked=["legal_list"],
        review_notes="Rekomendacja testowa po porównaniu źródeł demonstracyjnych.",
        mapping_version="0.2",
        source_snapshot_date="2026-11-27",
        evidence_ids=[official["evidence_id"], supporting["evidence_id"]],
        available_evidence_ids=[official["evidence_id"], supporting["evidence_id"]],
    )
    append_review_event(log, event)
    metrics = dashboard_metrics([CANDIDATE], load_review_events(log), PRODUCTS)

    assert metrics["pending_reviews"] == 0
    assert metrics["positive_recommendations"] == 1
    assert metrics["needs_more_evidence"] == 0
    assert metrics["reviewer_activity"][0]["reviewer_code"] == "TEST-FARM-01"
    assert metrics["candidate_rows"][0]["review_status"] == "supports_candidate"


def test_queue_filters_by_substance_product_and_status():
    rows = build_candidate_rows([CANDIDATE], PRODUCTS, [])

    assert len(filter_candidate_rows(rows, search_query="Elvanse lisdexamfetamini")) == 1
    assert len(filter_candidate_rows(rows, substance_filter="Lisdexamfetamini dimesylas")) == 1
    assert len(filter_candidate_rows(rows, product_filter="Elvanse")) == 1
    assert len(filter_candidate_rows(rows, status_filter="awaiting_review")) == 1
    assert filter_candidate_rows(rows, product_filter="Nieznany") == []
