"""Business summaries and filters for mapping-candidate review workflows."""
from __future__ import annotations

from collections import Counter
from typing import Any

from .evidence_manager import evidence_completeness, get_current_evidence
from .review_workflow import ALLOWED_OUTCOMES
from .rpl_catalog import normalize_text
from .substance_mapping import normalize_substance_label

OUTCOME_LABELS = {
    "supports_candidate": "Popiera kandydata",
    "needs_more_evidence": "Potrzebne dodatkowe dowody",
    "does_not_support_candidate": "Nie popiera kandydata",
}
QUEUE_STATUS_LABELS = {
    "awaiting_review": "Oczekuje na recenzję",
    "needs_more_evidence": "Wymaga dodatkowych dowodów",
    "supports_candidate": "Rekomendacja pozytywna",
    "does_not_support_candidate": "Rekomendacja negatywna",
}


def review_recommendations(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        event for event in events
        if event.get("event_type") == "mapping_review_recommendation_recorded"
        and event.get("review_outcome") in ALLOWED_OUTCOMES
    ]


def latest_recommendations(events: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for event in review_recommendations(events):
        candidate_id = str(event.get("candidate_id", ""))
        if candidate_id:
            latest[candidate_id] = event
    return latest


def candidate_products(candidate: dict[str, Any], products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    aliases = {
        normalize_substance_label(value)
        for value in candidate.get("rpl_exact_aliases", [])
        if str(value).strip()
    }
    aliases.discard("")
    matches = []
    for product in products:
        product_aliases = {
            normalize_substance_label(product.get("common_name", "")),
            normalize_substance_label(product.get("active_ingredient", "")),
        }
        product_aliases.discard("")
        if aliases.intersection(product_aliases):
            matches.append(product)
    matches.sort(key=lambda item: (
        normalize_text(item.get("name", "")),
        normalize_text(item.get("strength", "")),
        str(item.get("product_id", "")),
    ))
    return matches


def _candidate_review_status(candidate_id: str, latest: dict[str, dict[str, Any]]) -> str:
    recommendation = latest.get(candidate_id)
    return str(recommendation.get("review_outcome")) if recommendation else "awaiting_review"


def build_candidate_rows(
    candidates: list[dict[str, Any]],
    products: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Combine each configured mapping with RPL scope, review history and evidence."""
    recommendations = review_recommendations(events)
    latest = latest_recommendations(events)
    counts = Counter(str(event.get("candidate_id", "")) for event in recommendations)
    output = []
    for candidate in candidates:
        candidate_id = str(candidate.get("candidate_id", ""))
        related = candidate_products(candidate, products)
        evidence = get_current_evidence(events, candidate_id)
        completeness = evidence_completeness(evidence)
        latest_event = latest.get(candidate_id)
        outcome = str(latest_event.get("review_outcome")) if latest_event else ""
        status = _candidate_review_status(candidate_id, latest)
        output.append({
            "candidate_id": candidate_id,
            "listed_name": str(candidate.get("listed_name", "")),
            "aliases": list(candidate.get("rpl_exact_aliases", [])),
            "group": str(candidate.get("group", "")),
            "list_item": str(candidate.get("list_item", "")),
            "mapping_status": str(candidate.get("status", "")),
            "review_status": status,
            "review_status_label": QUEUE_STATUS_LABELS.get(status, status),
            "latest_outcome": outcome,
            "latest_outcome_label": OUTCOME_LABELS.get(outcome, "Brak rekomendacji"),
            "latest_recommendation": latest_event,
            "recommendation_count": counts[candidate_id],
            "product_count": len(related),
            "products": related,
            "evidence": evidence,
            "evidence_completeness": completeness,
            "evidence_status_label": "Kompletne" if completeness["complete"] else "Brakuje: " + ", ".join(completeness["missing_types"]),
        })
    return output


def filter_candidate_rows(
    rows: list[dict[str, Any]],
    *,
    search_query: str = "",
    substance_filter: str = "",
    product_filter: str = "",
    status_filter: str = "",
) -> list[dict[str, Any]]:
    query = normalize_text(search_query)
    tokens = [token for token in query.split() if token]
    normalized_substance = normalize_text(substance_filter)
    normalized_product = normalize_text(product_filter)
    filtered = []
    for row in rows:
        candidate = " ".join([row["listed_name"], *row["aliases"]])
        product_text = " ".join(
            " ".join(str(product.get(field, "")) for field in ("name", "common_name", "active_ingredient", "product_id"))
            for product in row["products"]
        )
        searchable = normalize_text(candidate + " " + product_text)
        if tokens and not all(token in searchable for token in tokens):
            continue
        if normalized_substance and normalized_substance not in {
            normalize_text(row["listed_name"]),
            *(normalize_text(alias) for alias in row["aliases"]),
        }:
            continue
        if normalized_product and normalized_product not in normalize_text(product_text):
            continue
        if status_filter and row["review_status"] != status_filter:
            continue
        filtered.append(row)
    return filtered


def dashboard_metrics(candidates: list[dict[str, Any]], events: list[dict[str, Any]], products: list[dict[str, Any]]) -> dict[str, Any]:
    rows = build_candidate_rows(candidates, products, events)
    recommendations = review_recommendations(events)
    latest = latest_recommendations(events)
    needs_evidence_ids = {
        row["candidate_id"] for row in rows
        if row["latest_outcome"] == "needs_more_evidence" or not row["evidence_completeness"]["complete"]
    }
    reviewer_counts: Counter[str] = Counter()
    reviewer_latest: dict[str, str] = {}
    for event in recommendations:
        reviewer = str(event.get("reviewer_code", "")).strip() or "Niepodany kod"
        reviewer_counts[reviewer] += 1
        reviewer_latest[reviewer] = str(event.get("created_at_utc", ""))
    reviewer_activity = [
        {"reviewer_code": reviewer, "recommendations": count, "last_activity_utc": reviewer_latest.get(reviewer, "")}
        for reviewer, count in sorted(reviewer_counts.items(), key=lambda item: (-item[1], item[0].casefold()))
    ]
    return {
        "all_candidates": len(candidates),
        "approved_mappings": sum(candidate.get("status") == "approved" for candidate in candidates),
        "pending_reviews": sum(1 for candidate in candidates if str(candidate.get("candidate_id", "")) not in latest),
        "positive_recommendations": sum(event.get("review_outcome") == "supports_candidate" for event in recommendations),
        "negative_recommendations": sum(event.get("review_outcome") == "does_not_support_candidate" for event in recommendations),
        "needs_more_evidence": len(needs_evidence_ids),
        "reviewer_activity": reviewer_activity,
        "candidate_rows": rows,
        "recommendation_count": len(recommendations),
    }

