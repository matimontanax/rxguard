"""Exact, auditable candidate mapping from RPL ingredient text to legal lists.

The module creates review candidates only. Text normalization is used to match
explicitly curated RPL aliases; it does not infer chemical equivalence, salt
identity, clinical suitability, or dispensing eligibility.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .rpl_catalog import normalize_text

_STRENGTH_SUFFIX = re.compile(
    r"\s+\d+(?:[.,]\d+)?\s*(?:microgram(?:s)?|mcg|μg|ug|mg|g|ml|iu|j\.?m\.?|mmol)\s*$",
    flags=re.IGNORECASE,
)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_substance_label(value: Any) -> str:
    """Normalize RPL substance labels and remove one terminal strength suffix.

    This is intentionally conservative: it does not remove salt names, prefixes,
    stereochemical descriptors, or words that could distinguish compounds.
    """
    text = normalize_text(value)
    text = _STRENGTH_SUFFIX.sub("", text).strip()
    text = _NON_ALNUM.sub(" ", text)
    return " ".join(text.split())


def load_mapping_candidates(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list):
        raise ValueError("Nieprawidłowy format mapowania substancji.")
    seen: set[str] = set()
    for item in data["candidates"]:
        if not isinstance(item, dict):
            raise ValueError("Każde mapowanie musi być obiektem JSON.")
        candidate_id = str(item.get("candidate_id", "")).strip()
        if not candidate_id or candidate_id in seen:
            raise ValueError("Mapowanie musi mieć niepusty, unikalny candidate_id.")
        seen.add(candidate_id)
        if not isinstance(item.get("rpl_exact_aliases"), list):
            raise ValueError(f"Mapowanie {candidate_id} musi zawierać listę rpl_exact_aliases.")
        if item.get("status") not in {"candidate_requires_expert_review", "approved", "suspended", "retired"}:
            raise ValueError(f"Nieznany status mapowania: {item.get('status')}.")
    return data


def classify_product_substance(product: dict[str, Any], mapping: dict[str, Any]) -> dict[str, Any]:
    """Return a legal-list mapping candidate based on exact curated RPL aliases.

    An exact alias produces a candidate only. Even an approved mapping is not
    used here to make a dispensing decision. No fuzzy or substring matching is
    performed.
    """
    source_fields = {
        "common_name": str(product.get("common_name") or "").strip(),
        "active_ingredient": str(product.get("active_ingredient") or "").strip(),
    }
    normalized_sources = {
        field: normalize_substance_label(value)
        for field, value in source_fields.items()
        if value
    }

    if not normalized_sources:
        return {
            "status": "unmapped",
            "reason": "Brak nazwy powszechnie stosowanej i zapisu substancji czynnej w rekordzie RPL.",
            "matches": [],
            "source_values": source_fields,
        }

    matches: list[dict[str, Any]] = []
    for candidate in mapping.get("candidates", []):
        aliases = {
            normalize_substance_label(alias)
            for alias in candidate.get("rpl_exact_aliases", [])
            if str(alias).strip()
        }
        matched_fields = [
            field for field, normalized in normalized_sources.items()
            if normalized in aliases
        ]
        if matched_fields:
            matches.append({
                **candidate,
                "matched_fields": matched_fields,
                "matched_values": {field: source_fields[field] for field in matched_fields},
                "match_method": "exact_normalized_rpl_alias",
            })

    if matches:
        return {
            "status": "candidate_found",
            "reason": "Dopasowano dokładny, wcześniej zdefiniowany alias tekstowy RPL. Klasyfikacja wymaga przeglądu eksperta.",
            "matches": matches,
            "source_values": source_fields,
        }

    return {
        "status": "unmapped",
        "reason": "Nie znaleziono dokładnego aliasu w ograniczonym katalogu mapowań RxGuard. Nie oznacza to, że produkt nie podlega kontroli prawnej.",
        "matches": [],
        "source_values": source_fields,
    }


def find_candidate_mapping(product: dict[str, Any], mapping: dict[str, Any]) -> list[dict[str, Any]]:
    """Backward-compatible helper returning exact matching candidates only."""
    return classify_product_substance(product, mapping)["matches"]
