"""Transparent product-identity and source-data diagnostics.

Grouping is strictly by exact normalized text from the RPL `common_name` or
`name` fields. It does not establish chemical equivalence or interchangeability.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from .rpl_catalog import normalize_text

IDENTITY_FIELDS = {
    "product_id": "Identyfikator produktu",
    "name": "Nazwa handlowa",
    "common_name": "Nazwa powszechnie stosowana",
    "active_ingredient": "Zapis substancji czynnej z RPL",
    "strength": "Moc",
    "dosage_form": "Postać farmaceutyczna",
    "route": "Droga podania",
}

# Generic RPL labels are not unique substance identifiers and must not be used
# to group products as if they described one specific active substance.
GENERIC_COMMON_NAMES = {
    normalize_text("Produkt złożony"),
    normalize_text("Preparat złożony"),
    normalize_text("Homeopatyczny produkt leczniczy"),
}


def field_status(product: dict[str, Any]) -> list[dict[str, str]]:
    rows = []
    for field, label in IDENTITY_FIELDS.items():
        value = str(product.get(field) or "").strip()
        rows.append({
            "field": field,
            "label": label,
            "status": "obecna" if value else "brak w migawce",
            "value": value or "—",
        })
    return rows


def identity_completeness(product: dict[str, Any]) -> dict[str, Any]:
    statuses = field_status(product)
    present = sum(row["status"] == "obecna" for row in statuses)
    missing = [row["label"] for row in statuses if row["status"] != "obecna"]
    return {
        "present": present,
        "total": len(statuses),
        "missing": missing,
        "complete": not missing,
        "rows": statuses,
    }


def exact_common_name_group(
    products: list[dict[str, Any]], selected: dict[str, Any], limit: int = 200
) -> dict[str, Any]:
    """Find records with the same exact normalized RPL common-name text."""
    raw_name = str(selected.get("common_name") or "").strip()
    normalized = normalize_text(raw_name)
    if not normalized or normalized in GENERIC_COMMON_NAMES:
        return {"groupable": False, "label": raw_name, "records": [], "total": 0}
    records = [p for p in products if normalize_text(p.get("common_name", "")) == normalized]
    records.sort(key=lambda p: (
        normalize_text(p.get("name", "")),
        normalize_text(p.get("strength", "")),
        str(p.get("product_id", "")),
    ))
    return {
        "groupable": True,
        "label": raw_name,
        "records": records[:limit],
        "total": len(records),
        "truncated": len(records) > limit,
    }


def exact_brand_variants(
    products: list[dict[str, Any]], selected: dict[str, Any], limit: int = 200
) -> dict[str, Any]:
    """Find same exact normalized brand-name records for variant comparison."""
    raw_name = str(selected.get("name") or "").strip()
    normalized = normalize_text(raw_name)
    if not normalized:
        return {"records": [], "total": 0, "distinct_common_names": []}
    records = [p for p in products if normalize_text(p.get("name", "")) == normalized]
    records.sort(key=lambda p: (
        normalize_text(p.get("strength", "")),
        normalize_text(p.get("dosage_form", "")),
        str(p.get("product_id", "")),
    ))
    common_names = sorted({
        str(p.get("common_name") or "").strip()
        for p in records if str(p.get("common_name") or "").strip()
    }, key=normalize_text)
    return {
        "records": records[:limit],
        "total": len(records),
        "distinct_common_names": common_names,
        "truncated": len(records) > limit,
    }


def summarize_matches(matches: list[dict[str, Any]]) -> dict[str, Any]:
    common_names = [normalize_text(p.get("common_name", "")) for p in matches]
    common_names = [value for value in common_names if value]
    ingredients_missing = sum(not str(p.get("active_ingredient") or "").strip() for p in matches)
    strengths = {normalize_text(p.get("strength", "")) for p in matches if str(p.get("strength") or "").strip()}
    forms = {normalize_text(p.get("dosage_form", "")) for p in matches if str(p.get("dosage_form") or "").strip()}
    return {
        "records": len(matches),
        "distinct_common_names": len(set(common_names)),
        "missing_active_ingredient": ingredients_missing,
        "distinct_strengths": len(strengths),
        "distinct_dosage_forms": len(forms),
        "common_name_values": sorted({
            str(p.get("common_name") or "").strip()
            for p in matches if str(p.get("common_name") or "").strip()
        }, key=normalize_text),
    }


def parse_package_entries(raw: str | None) -> dict[str, Any]:
    """Split the RPL multiline package text into raw metadata/description pairs.

    Header segments are preserved verbatim. The parser does not infer a
    dispensable unit count, dose basis, reimbursement or prescription category.
    """
    lines = [line.strip() for line in str(raw or "").splitlines() if line.strip()]
    entries: list[dict[str, Any]] = []
    orphan_lines: list[str] = []
    current: dict[str, Any] | None = None

    for line in lines:
        if "¦" in line:
            if current is not None:
                current["description"] = " ".join(current.pop("description_lines")).strip()
                entries.append(current)
            current = {
                "raw_header": line,
                "header_segments": [part.strip() for part in line.split("¦")],
                "description_lines": [],
            }
        elif current is not None:
            current["description_lines"].append(line)
        else:
            orphan_lines.append(line)

    if current is not None:
        current["description"] = " ".join(current.pop("description_lines")).strip()
        entries.append(current)

    return {"entries": entries, "orphan_lines": orphan_lines, "count": len(entries)}
