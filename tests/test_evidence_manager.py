import pytest

from rxguard.evidence_manager import (
    evidence_completeness,
    get_current_evidence,
    get_evidence_history,
    save_evidence_source,
    validate_evidence_source,
)
from rxguard.review_workflow import load_review_events, verify_review_files


def source(**overrides):
    values = {
        "document_name": "Tekst aktu prawnego",
        "url": "https://example.gov.pl/source",
        "access_date": "2026-11-27",
        "description": "Oficjalne źródło do weryfikacji pozycji wykazu.",
        "source_type": "official",
    }
    values.update(overrides)
    return values


def test_source_requires_http_url_access_date_and_type():
    assert validate_evidence_source(**source())["source_type"] == "official"
    with pytest.raises(ValueError, match="http://"):
        validate_evidence_source(**source(url="javascript:alert(1)"))
    with pytest.raises(ValueError, match="RRRR-MM-DD"):
        validate_evidence_source(**source(access_date="27.11.2026"))
    with pytest.raises(ValueError, match="rodzaj"):
        validate_evidence_source(**source(source_type="unknown"))


def test_evidence_add_and_revision_preserve_a_history(tmp_path):
    log = tmp_path / "review.jsonl"
    first_event = save_evidence_source(log, candidate_id="C-1", **source())
    evidence_id = first_event["evidence_id"]
    second_event = save_evidence_source(
        log,
        candidate_id="C-1",
        evidence_id=evidence_id,
        **source(document_name="Zaktualizowany tekst aktu", access_date="2026-11-28"),
    )
    events = load_review_events(log)
    current = get_current_evidence(events, "C-1")
    history = get_evidence_history(events, "C-1")

    assert len(current) == 1
    assert current[0]["document_name"] == "Zaktualizowany tekst aktu"
    assert current[0]["evidence_id"] == evidence_id
    assert len(history) == 2
    assert second_event["evidence_before"]["document_name"] == "Tekst aktu prawnego"
    assert verify_review_files(log)["valid"] is True


def test_duplicate_source_url_is_rejected_without_rewriting(tmp_path):
    log = tmp_path / "review.jsonl"
    save_evidence_source(log, candidate_id="C-1", **source())
    before = log.read_bytes()

    with pytest.raises(ValueError, match="już zapisane"):
        save_evidence_source(log, candidate_id="C-1", **source(document_name="Inny tytuł"))

    assert log.read_bytes() == before
    assert len(load_review_events(log)) == 1


def test_completeness_requires_both_source_types():
    official = {"evidence_id": "1", "source_type": "official"}
    supporting = {"evidence_id": "2", "source_type": "supporting"}

    assert evidence_completeness([])["missing_types"] == ["official", "supporting"]
    assert evidence_completeness([official])["complete"] is False
    assert evidence_completeness([official, supporting])["complete"] is True
