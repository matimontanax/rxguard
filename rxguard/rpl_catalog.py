"""Search helpers for the user-provided Polish RPL snapshot.

The module searches and filters source fields only. It deliberately does not
infer chemical equivalence, salt interchangeability, legal prescription
correctness, clinical safety, reimbursement or dispensing eligibility.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any


def normalize_text(value: Any) -> str:
    """Case/diacritic-insensitive text normalization for search only."""
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKD", text.casefold()).replace("ł", "l")
    return "".join(char for char in text if not unicodedata.combining(char)).strip()


def load_products(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    with source.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("Baza produktów ma nieprawidłowy format: oczekiwano listy.")
    return data


def load_product_catalog(
    rpl_path: str | Path,
    demo_path: str | Path,
    *,
    prefer_rpl: bool = True,
) -> tuple[list[dict[str, Any]], str]:
    """Load a local RPL snapshot when available, otherwise use fictional demo data."""
    rpl_source = Path(rpl_path)
    if prefer_rpl and rpl_source.is_file():
        return load_products(rpl_source), "rpl"
    return load_products(demo_path), "demo"


def _product_search_blob(product: dict[str, Any]) -> str:
    fields = (
        "name", "common_name", "active_ingredient", "strength", "dosage_form",
        "route", "atc_code", "product_id", "authorization_number",
    )
    return " ".join(normalize_text(product.get(field, "")) for field in fields)


def search_products(
    products: list[dict[str, Any]],
    query: str,
    limit: int = 100,
    *,
    strength_filter: str | None = None,
    dosage_form_filter: str | None = None,
    route_filter: str | None = None,
    atc_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Search RPL fields and apply exact-value filters.

    All query tokens must be present somewhere in the combined source fields.
    Exact phrase/prefix matches rank higher. Filters compare normalized source
    values; they do not transform product strengths or infer equivalents.
    """
    normalized_query = normalize_text(query)
    if limit < 1:
        raise ValueError("limit musi być większy od zera.")
    if not normalized_query:
        return []

    tokens = [token for token in normalized_query.split() if token]
    ranked: list[tuple[tuple[int, int, str, str, str], dict[str, Any]]] = []

    for product in products:
        if strength_filter and normalize_text(product.get("strength", "")) != normalize_text(strength_filter):
            continue
        if dosage_form_filter and normalize_text(product.get("dosage_form", "")) != normalize_text(dosage_form_filter):
            continue
        if route_filter and normalize_text(product.get("route", "")) != normalize_text(route_filter):
            continue
        if atc_filter and normalize_text(product.get("atc_code", "")) != normalize_text(atc_filter):
            continue

        name = normalize_text(product.get("name", ""))
        common_name = normalize_text(product.get("common_name", ""))
        ingredient = normalize_text(product.get("active_ingredient", ""))
        atc = normalize_text(product.get("atc_code", ""))
        product_id = normalize_text(product.get("product_id", ""))
        strength = normalize_text(product.get("strength", ""))
        blob = _product_search_blob(product)

        if tokens and not all(token in blob for token in tokens):
            continue

        if not normalized_query:
            rank = 10
        elif name == normalized_query:
            rank = 0
        elif common_name == normalized_query:
            rank = 1
        elif ingredient == normalized_query:
            rank = 2
        elif product_id == normalized_query:
            rank = 3
        elif name.startswith(normalized_query):
            rank = 4
        elif normalized_query in name:
            rank = 5
        elif normalized_query in common_name:
            rank = 6
        elif normalized_query in ingredient:
            rank = 7
        elif normalized_query in atc:
            rank = 8
        else:
            rank = 9

        key = (rank, len(name), name, strength, str(product.get("product_id", "")))
        ranked.append((key, product))

    ranked.sort(key=lambda item: item[0])
    return [product for _, product in ranked[:limit]]


def get_filter_options(matches: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Return exact distinct filter values from an already-computed result set."""
    fields = {
        "strength": "Moc",
        "dosage_form": "Postać",
        "route": "Droga podania",
        "atc_code": "ATC",
    }
    output: dict[str, list[str]] = {}
    for field in fields:
        values = {
            str(product.get(field, "")).strip()
            for product in matches
            if str(product.get(field, "")).strip()
        }
        output[field] = sorted(values, key=lambda value: (normalize_text(value), value))
    return output
