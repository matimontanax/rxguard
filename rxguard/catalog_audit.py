"""Completeness and consistency checks for the bundled RPL snapshot.

These checks describe source-data quality only. They do not validate a
prescription, product authorisation status, clinical safety or legal compliance.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

FIELD_LABELS = {
    "product_id": "Identyfikator produktu",
    "name": "Nazwa produktu",
    "common_name": "Nazwa powszechnie stosowana",
    "active_ingredient": "Substancja czynna",
    "strength": "Moc",
    "dosage_form": "Postać farmaceutyczna",
    "route": "Droga podania",
    "atc_code": "Kod ATC",
    "packages": "Informacje o opakowaniach",
    "authorization_holder": "Podmiot odpowiedzialny",
    "authorization_number": "Numer pozwolenia",
    "leaflet_url": "Link do ulotki",
    "characteristic_url": "Link do ChPL",
}


def summarize_catalog(products: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(products)
    fields: list[dict[str, Any]] = []
    missing_by_field: dict[str, list[str]] = {}

    for field, label in FIELD_LABELS.items():
        missing_ids: list[str] = []
        present = 0
        for product in products:
            value = product.get(field)
            if value is None or not str(value).strip():
                missing_ids.append(str(product.get("product_id") or "(brak ID)"))
            else:
                present += 1
        fields.append({
            "field": field,
            "label": label,
            "present": present,
            "missing": total - present,
            "completeness_pct": round((present / total * 100), 2) if total else 0.0,
        })
        missing_by_field[field] = missing_ids

    ids = [str(p.get("product_id", "")).strip() for p in products if str(p.get("product_id", "")).strip()]
    id_counts = Counter(ids)
    duplicate_ids = sorted([product_id for product_id, count in id_counts.items() if count > 1])

    return {
        "total_records": total,
        "unique_product_ids": len(id_counts),
        "records_without_product_id": total - len(ids),
        "duplicate_product_ids": duplicate_ids,
        "duplicate_product_id_count": len(duplicate_ids),
        "fields": fields,
        "missing_by_field": missing_by_field,
    }
