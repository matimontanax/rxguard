"""Validated evidence-source records stored as append-only audit events."""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from .review_workflow import append_review_event, verify_review_files, load_review_events

ALLOWED_EVIDENCE_TYPES = {"official", "supporting"}
EVIDENCE_TYPE_LABELS = {"official": "Oficjalne", "supporting": "Pomocnicze"}
REQUIRED_EVIDENCE_TYPES = {"official", "supporting"}


def validate_evidence_source(
    *,
    document_name: str,
    url: str,
    access_date: str,
    description: str,
    source_type: str,
) -> dict[str, str]:
    """Normalize and validate a source form before it enters the audit log."""
    document_name = str(document_name).strip()
    url = str(url).strip()
    access_date = str(access_date).strip()
    description = str(description).strip()
    if not document_name or len(document_name) > 240:
        raise ValueError("Nazwa dokumentu jest wymagana i może mieć maksymalnie 240 znaków.")
    if len(url) > 2048:
        raise ValueError("Adres URL może mieć maksymalnie 2048 znaków.")
    if any(ord(char) < 32 for char in url):
        raise ValueError("Adres URL zawiera niedozwolone znaki sterujące.")
    try:
        parsed = urlsplit(url)
        parsed_port = parsed.port
        hostname = parsed.hostname
    except ValueError as exc:
        raise ValueError("Podaj poprawny adres źródła rozpoczynający się od http:// lub https://.") from exc
    if (
        parsed.scheme not in {"http", "https"}
        or not hostname
        or parsed.username
        or parsed.password
        or parsed_port == 0
    ):
        raise ValueError("Podaj poprawny adres źródła rozpoczynający się od http:// lub https://.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", access_date):
        raise ValueError("Data dostępu musi mieć format RRRR-MM-DD.")
    try:
        date.fromisoformat(access_date)
    except (TypeError, ValueError) as exc:
        raise ValueError("Data dostępu musi mieć format RRRR-MM-DD.") from exc
    if not description or len(description) > 3000:
        raise ValueError("Opis źródła jest wymagany i może mieć maksymalnie 3000 znaków.")
    if source_type not in ALLOWED_EVIDENCE_TYPES:
        raise ValueError("Nieprawidłowy rodzaj źródła; wybierz oficjalne albo pomocnicze.")
    return {
        "document_name": document_name,
        "url": url,
        "access_date": access_date,
        "description": description,
        "source_type": source_type,
    }


def get_current_evidence(events: list[dict[str, Any]], candidate_id: str) -> list[dict[str, Any]]:
    """Rebuild a candidate's current evidence view from its immutable event history."""
    current: dict[str, dict[str, Any]] = {}
    for event in events:
        if event.get("candidate_id") != candidate_id:
            continue
        event_type = event.get("event_type")
        if event_type == "evidence_source_added":
            source = event.get("evidence_after")
            if isinstance(source, dict) and source.get("evidence_id"):
                current[str(source["evidence_id"])] = dict(source)
        elif event_type == "evidence_source_updated":
            source = event.get("evidence_after")
            if isinstance(source, dict) and source.get("evidence_id"):
                current[str(source["evidence_id"])] = dict(source)
    return sorted(current.values(), key=lambda item: (item.get("document_name", "").casefold(), item.get("evidence_id", "")))


def get_evidence_history(events: list[dict[str, Any]], candidate_id: str | None = None) -> list[dict[str, Any]]:
    return [
        event for event in events
        if event.get("event_type") in {"evidence_source_added", "evidence_source_updated"}
        and (candidate_id is None or event.get("candidate_id") == candidate_id)
    ]


def evidence_completeness(sources: list[dict[str, Any]]) -> dict[str, Any]:
    available = {str(item.get("source_type", "")) for item in sources}
    missing = sorted(REQUIRED_EVIDENCE_TYPES - available)
    counts = {kind: sum(item.get("source_type") == kind for item in sources) for kind in sorted(ALLOWED_EVIDENCE_TYPES)}
    return {
        "complete": not missing,
        "missing_types": missing,
        "counts": counts,
        "source_count": len(sources),
    }


def save_evidence_source(
    path: str | Path,
    *,
    candidate_id: str,
    document_name: str,
    url: str,
    access_date: str,
    description: str,
    source_type: str,
    evidence_id: str | None = None,
    changed_by: str = "local_operator",
) -> dict[str, Any]:
    """Add a source or append a revision; source history is never overwritten."""
    candidate_id = str(candidate_id).strip()
    if not candidate_id:
        raise ValueError("Wybierz kandydata przed zapisaniem źródła.")
    changed_by = str(changed_by).strip() or "local_operator"
    if len(changed_by) > 80 or any(ord(char) < 32 for char in changed_by):
        raise ValueError("Kod osoby zapisującej może mieć maksymalnie 80 znaków i nie może zawierać znaków sterujących.")
    source_values = validate_evidence_source(
        document_name=document_name,
        url=url,
        access_date=access_date,
        description=description,
        source_type=source_type,
    )
    events = load_review_events(path)
    integrity = verify_review_files(path)
    if not integrity["valid"]:
        raise ValueError("Nie można zmieniać dowodów: dziennik audytowy jest niespójny. " + integrity["reason"])
    current = get_current_evidence(events, candidate_id)
    existing = None
    if evidence_id:
        existing = next((item for item in current if item.get("evidence_id") == evidence_id), None)
        if existing is None:
            raise ValueError("Nie znaleziono źródła do aktualizacji. Historia nie została zmieniona.")
    duplicate_url = any(
        item.get("url", "").casefold() == source_values["url"].casefold()
        and item.get("evidence_id") != evidence_id
        for item in current
    )
    if duplicate_url:
        raise ValueError("To źródło URL jest już zapisane dla tego kandydata.")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    source_record = {
        "evidence_id": evidence_id or str(uuid4()),
        **source_values,
        "created_at_utc": existing.get("created_at_utc", now) if existing else now,
        "updated_at_utc": now if existing else None,
    }
    event = {
        "event_id": str(uuid4()),
        "event_type": "evidence_source_updated" if existing else "evidence_source_added",
        "created_at_utc": now,
        "candidate_id": candidate_id,
        "evidence_id": source_record["evidence_id"],
        "changed_by": changed_by,
        "reviewer_identity_status": "not_authenticated_by_prototype",
        "evidence_before": dict(existing) if existing else None,
        "evidence_after": source_record,
        "decision_effect": "evidence_record_only_no_mapping_approval",
        "previous_event_hash": "GENESIS",
    }
    return append_review_event(path, event)


def evidence_display_rows(sources: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {
            "Typ źródła": EVIDENCE_TYPE_LABELS.get(str(item.get("source_type", "")), "Nieznany"),
            "Dokument": str(item.get("document_name", "")),
            "URL": str(item.get("url", "")),
            "Data dostępu": str(item.get("access_date", "")),
            "Opis": str(item.get("description", "")),
            "ID dowodu": str(item.get("evidence_id", "")),
        }
        for item in sources
    ]

