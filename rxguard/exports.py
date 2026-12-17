"""CSV, JSON and integrity-checked JSONL exports for the review prototype."""
from __future__ import annotations

from datetime import datetime, timezone
import csv
import hashlib
import io
import json
from typing import Any

from .review_analytics import build_candidate_rows, latest_recommendations, review_recommendations
from .review_workflow import _head_hash, verify_review_log


def _csv_text(rows: list[dict[str, Any]], fields: list[str]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def candidate_report_rows(
    candidates: list[dict[str, Any]],
    products: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows = build_candidate_rows(candidates, products, events)
    output = []
    for row in rows:
        latest = row["latest_recommendation"] or {}
        output.append({
            "candidate_id": row["candidate_id"],
            "listed_name": row["listed_name"],
            "rpl_aliases": "; ".join(row["aliases"]),
            "group": row["group"],
            "list_item": row["list_item"],
            "mapping_status": row["mapping_status"],
            "review_status": row["review_status"],
            "latest_outcome": row["latest_outcome"],
            "reviewer_code": latest.get("reviewer_code", ""),
            "recommendation_count": row["recommendation_count"],
            "related_rpl_products": row["product_count"],
            "official_evidence_count": row["evidence_completeness"]["counts"]["official"],
            "supporting_evidence_count": row["evidence_completeness"]["counts"]["supporting"],
            "missing_evidence_types": "; ".join(row["evidence_completeness"]["missing_types"]),
        })
    return output


def export_candidates_csv(candidates: list[dict[str, Any]], products: list[dict[str, Any]], events: list[dict[str, Any]]) -> str:
    fields = [
        "candidate_id", "listed_name", "rpl_aliases", "group", "list_item", "mapping_status",
        "review_status", "latest_outcome", "reviewer_code", "recommendation_count",
        "related_rpl_products", "official_evidence_count", "supporting_evidence_count", "missing_evidence_types",
    ]
    return _csv_text(candidate_report_rows(candidates, products, events), fields)


def export_review_history_csv(events: list[dict[str, Any]]) -> str:
    rows = [{
        "event_id": event.get("event_id", ""),
        "created_at_utc": event.get("created_at_utc", ""),
        "candidate_id": event.get("candidate_id", ""),
        "listed_name": event.get("listed_name", ""),
        "reviewer_code": event.get("reviewer_code", ""),
        "reviewer_role": event.get("reviewer_role", ""),
        "review_outcome": event.get("review_outcome", ""),
        "evidence_ids": "; ".join(str(item) for item in event.get("evidence_ids", [])),
        "review_notes": event.get("review_notes", ""),
        "decision_effect": event.get("decision_effect", ""),
        "event_hash": event.get("event_hash", ""),
    } for event in review_recommendations(events)]
    fields = [
        "event_id", "created_at_utc", "candidate_id", "listed_name", "reviewer_code", "reviewer_role",
        "review_outcome", "evidence_ids", "review_notes", "decision_effect", "event_hash",
    ]
    return _csv_text(rows, fields)


def export_verification_report_csv(
    candidates: list[dict[str, Any]],
    products: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> str:
    rows = build_candidate_rows(candidates, products, events)
    output = []
    for row in rows:
        reasons = []
        if row["mapping_status"] == "candidate_requires_expert_review":
            reasons.append("Mapowanie oczekuje na niezależną weryfikację")
        if row["latest_outcome"] == "needs_more_evidence":
            reasons.append("Ostatnia rekomendacja wymaga dodatkowych dowodów")
        if row["evidence_completeness"]["missing_types"]:
            reasons.append("Brak źródeł: " + ", ".join(row["evidence_completeness"]["missing_types"]))
        if not row["latest_recommendation"]:
            reasons.append("Nie zapisano jeszcze rekomendacji")
        if reasons:
            output.append({
                "candidate_id": row["candidate_id"],
                "listed_name": row["listed_name"],
                "group": row["group"],
                "list_item": row["list_item"],
                "review_status": row["review_status"],
                "reasons": "; ".join(reasons),
                "related_rpl_products": row["product_count"],
            })
    fields = ["candidate_id", "listed_name", "group", "list_item", "review_status", "reasons", "related_rpl_products"]
    return _csv_text(output, fields)


def export_evidence_history_csv(events: list[dict[str, Any]]) -> str:
    rows = []
    for event in events:
        if event.get("event_type") not in {"evidence_source_added", "evidence_source_updated"}:
            continue
        source = event.get("evidence_after") or {}
        rows.append({
            "event_id": event.get("event_id", ""),
            "event_type": event.get("event_type", ""),
            "created_at_utc": event.get("created_at_utc", ""),
            "candidate_id": event.get("candidate_id", ""),
            "evidence_id": event.get("evidence_id", ""),
            "source_type": source.get("source_type", ""),
            "document_name": source.get("document_name", ""),
            "url": source.get("url", ""),
            "access_date": source.get("access_date", ""),
            "changed_by": event.get("changed_by", ""),
            "event_hash": event.get("event_hash", ""),
        })
    fields = [
        "event_id", "event_type", "created_at_utc", "candidate_id", "evidence_id", "source_type",
        "document_name", "url", "access_date", "changed_by", "event_hash",
    ]
    return _csv_text(rows, fields)


def export_full_json(
    *,
    products: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    events: list[dict[str, Any]],
    metadata: dict[str, Any],
    rules: dict[str, Any] | None = None,
    legal_sources: dict[str, Any] | None = None,
) -> str:
    """Create a complete, non-decision-making snapshot of app data."""
    latest = latest_recommendations(events)
    source = {
        "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prototype_notice": "RxGuard jest prototypem edukacyjnym. Rekomendacje nie zatwierdzają mapowań ani nie oceniają realizacji recept.",
        "source_metadata": metadata,
        "mapping_candidates": candidates,
        "latest_recommendations_by_candidate": latest,
        "review_and_evidence_events": events,
        "rpl_human_products": products,
        "rules_registry": rules or {},
        "legal_sources": legal_sources or {},
    }
    return json.dumps(source, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def create_audit_jsonl_export(
    events: list[dict[str, Any]],
    source_audit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize and verify the exported JSONL, then produce a small manifest."""
    content = "".join(json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for event in events)
    exported_events = [json.loads(line) for line in content.splitlines() if line.strip()]
    expected_count = len(events)
    expected_head = _head_hash(events)
    exported_integrity = verify_review_log(
        exported_events,
        expected_event_count=expected_count,
        expected_head_hash=expected_head,
    )
    source_valid = source_audit.get("valid", True) if source_audit is not None else verify_review_log(events)["valid"]
    after_export_valid = bool(source_valid and exported_integrity["valid"])
    raw = content.encode("utf-8")
    manifest = {
        "schema_version": 1,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "file_name": "rxguard_mapping_review_events.jsonl",
        "event_count": expected_count,
        "last_event_hash": expected_head,
        "sha256_of_exported_jsonl": hashlib.sha256(raw).hexdigest(),
        "source_integrity_valid": bool(source_valid),
        "integrity_after_export": after_export_valid,
        "verification_reason": exported_integrity["reason"],
        "notice": "Manifest jest lokalnym raportem kontrolnym, a nie podpisem ani zewnętrznym poświadczeniem.",
    }
    return {"content": content, "manifest": manifest, "integrity": exported_integrity}

