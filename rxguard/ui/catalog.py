from __future__ import annotations

from typing import Any

import streamlit as st

from ..product_identity import (
    exact_brand_variants,
    exact_common_name_group,
    identity_completeness,
    parse_package_entries,
    summarize_matches,
)
from ..rpl_catalog import get_filter_options, search_products
from ..substance_mapping import classify_product_substance, find_candidate_mapping
from .shared import page_header


def _product_label(product: dict[str, Any]) -> str:
    return (
        f"{product.get('name') or 'Bez nazwy'} · {product.get('strength') or 'brak mocy'} · "
        f"{product.get('dosage_form') or 'brak postaci'} · ID {product.get('product_id', '—')}"
    )


def _render_product_search(products: list[dict[str, Any]], mapping: dict[str, Any]) -> None:
    st.subheader("Wyszukiwanie produktu i wariantów")
    st.caption("Wyszukiwanie obejmuje nazwę handlową, nazwę powszechną, substancję czynną, moc, postać, ATC i identyfikatory.")
    query = st.text_input(
        "Szukaj produktu lub substancji",
        placeholder="Np. Elvanse, Lisdexamfetamini dimesylas albo 100494452",
        key="v09_product_query",
    )
    if not query.strip():
        st.info("Wpisz nazwę produktu, substancję lub identyfikator, aby zobaczyć rekordy RPL.")
        return

    matches_all = search_products(products, query, limit=max(len(products), 1))
    options = get_filter_options(matches_all)
    columns = st.columns(4)
    filters: dict[str, str | None] = {}
    for column, field, label in zip(columns, ("strength", "dosage_form", "route", "atc_code"), ("Moc", "Postać", "Droga", "ATC")):
        values = options[field]
        if len(values) <= 100:
            selected = column.selectbox(label, ["Wszystkie"] + values, key=f"v09_filter_{field}")
        else:
            selected = column.text_input(f"{label} – dokładna wartość", key=f"v09_filter_{field}_text")
        filters[field] = None if selected in ("Wszystkie", "") else selected

    results = search_products(
        products,
        query,
        limit=250,
        strength_filter=filters["strength"],
        dosage_form_filter=filters["dosage_form"],
        route_filter=filters["route"],
        atc_filter=filters["atc_code"],
    )
    st.caption(f"Wyniki po filtrach: {len(results):,}".replace(",", " ") + (" · lista ograniczona do 250" if len(results) == 250 else ""))
    if not results:
        st.info("Nie znaleziono pasujących rekordów w lokalnej migawce RPL.")
        return

    summary = summarize_matches(matches_all)
    stats = st.columns(4)
    stats[0].metric("Rekordy dla frazy", summary["records"])
    stats[1].metric("Różne nazwy powszechne", summary["distinct_common_names"])
    stats[2].metric("Różne moce", summary["distinct_strengths"])
    stats[3].metric("Różne postacie", summary["distinct_dosage_forms"])
    if summary["distinct_common_names"] > 1:
        st.warning("Wyniki zawierają różne nazwy powszechne. Nie łączymy ich automatycznie jako jednego składnika.")
    if summary["missing_active_ingredient"]:
        st.warning(f"{summary['missing_active_ingredient']} rekordów nie ma uzupełnionego pola substancji czynnej w migawce.")

    st.dataframe([{
        "Nazwa produktu": item.get("name") or "—",
        "Nazwa powszechna (RPL)": item.get("common_name") or "—",
        "Substancja czynna": item.get("active_ingredient") or "—",
        "Moc": item.get("strength") or "—",
        "Postać": item.get("dosage_form") or "—",
        "Droga": item.get("route") or "—",
        "ID produktu": item.get("product_id") or "—",
    } for item in results], use_container_width=True, hide_index=True)

    by_id = {str(item.get("product_id")): item for item in results if str(item.get("product_id", "")).strip()}
    if not by_id:
        return
    selected_id = st.selectbox("Karta konkretnego rekordu", list(by_id), format_func=lambda product_id: _product_label(by_id[product_id]))
    selected = by_id[selected_id]
    st.markdown("### Szczegóły produktu")
    left, right = st.columns(2)
    with left:
        st.write(f"**Nazwa handlowa:** {selected.get('name') or 'Brak w źródle'}")
        st.write(f"**Nazwa powszechnie stosowana:** {selected.get('common_name') or 'Brak w źródle'}")
        st.write(f"**Substancja czynna – zapis RPL:** {selected.get('active_ingredient') or 'Brak w źródle'}")
        st.write(f"**Moc:** {selected.get('strength') or 'Brak w źródle'}")
    with right:
        st.write(f"**Postać / droga:** {selected.get('dosage_form') or '—'} · {selected.get('route') or '—'}")
        st.write(f"**ID produktu:** {selected.get('product_id') or '—'}")
        st.write(f"**ATC:** {selected.get('atc_code') or '—'}")
        st.write(f"**Podmiot odpowiedzialny:** {selected.get('authorization_holder') or '—'}")
        st.write(f"**Numer pozwolenia:** {selected.get('authorization_number') or '—'}")

    matches = find_candidate_mapping(selected, mapping)
    if matches:
        st.markdown("#### Kandydat mapowania")
        for candidate in matches:
            st.warning(
                f"Możliwe dopasowanie: {candidate.get('listed_name')} · grupa {candidate.get('group')} · "
                "kandydat do niezależnej weryfikacji."
            )
            st.caption(candidate.get("legal_reference", ""))

    completeness = identity_completeness(selected)
    st.markdown("#### Kompletność danych identyfikacyjnych")
    st.metric("Pola obecne", f"{completeness['present']}/{completeness['total']}")
    if completeness["missing"]:
        st.warning("Brakujące pola: " + ", ".join(completeness["missing"]))
    st.dataframe([{
        "Pole": row["label"],
        "Status migawki": row["status"],
        "Wartość źródłowa": row["value"],
    } for row in completeness["rows"]], use_container_width=True, hide_index=True)

    st.markdown("#### Warianty tej samej nazwy handlowej")
    brand = exact_brand_variants(products, selected)
    if brand["total"] > 1:
        if len(brand["distinct_common_names"]) > 1:
            st.warning("Ta sama nazwa handlowa występuje z różnymi zapisami nazwy powszechnej. Nie łączymy rekordów automatycznie.")
        st.dataframe([{
            "ID produktu": item.get("product_id", ""),
            "Moc": item.get("strength", "—"),
            "Postać": item.get("dosage_form", "—"),
            "Nazwa powszechna": item.get("common_name", "—"),
        } for item in brand["records"]], use_container_width=True, hide_index=True)
    else:
        st.caption("Brak innych rekordów o identycznym zapisie nazwy handlowej.")

    st.markdown("#### Rekordy z identycznym zapisem nazwy powszechnie stosowanej")
    common = exact_common_name_group(products, selected)
    if common["groupable"]:
        st.caption(f"Dokładny zapis: {common['label']} · rekordów: {common['total']}. Grupowanie tekstowe nie potwierdza równoważności chemicznej.")
        st.dataframe([{
            "Nazwa produktu": item.get("name", "—"),
            "Moc": item.get("strength", "—"),
            "Postać": item.get("dosage_form", "—"),
            "ID produktu": item.get("product_id", "—"),
        } for item in common["records"][:200]], use_container_width=True, hide_index=True)
    else:
        st.caption("Brak specyficznego zapisu nazwy powszechnej do grupowania.")

    package = parse_package_entries(selected.get("packages"))
    st.markdown("#### Opis opakowań z RPL")
    if package["entries"]:
        st.dataframe([{
            "Segmenty nagłówka (RPL)": " | ".join(item["header_segments"]),
            "Opis źródłowy": item["description"] or "—",
        } for item in package["entries"]], use_container_width=True, hide_index=True)
    elif selected.get("packages"):
        st.code(selected["packages"], language=None)
    else:
        st.caption("W migawce brak informacji o opakowaniu.")

    for label, field in (("Ulotka", "leaflet_url"), ("Charakterystyka Produktu Leczniczego", "characteristic_url"), ("Komunikaty bezpieczeństwa", "safety_messages_url")):
        if selected.get(field):
            st.link_button(f"Otwórz: {label}", selected[field])
    st.info(
        "RxGuard porównuje zapisy katalogowe. Nie rozstrzyga tożsamości soli, estrów, izomerów ani zamienności produktów; "
        "nie używa tych danych do oceny prawidłowości ani realizacji recepty."
    )


def _render_mapping_lookup(products: list[dict[str, Any]], mapping: dict[str, Any], metadata: dict[str, Any]) -> None:
    st.subheader("Kandydacka klasyfikacja substancji")
    st.warning("Dopasowanie jest dokładnym aliasem tekstowym i tworzy wyłącznie kandydata. Nie aktywuje reguł ani nie podejmuje decyzji.")
    query = st.text_input("Wyszukaj produkt w migawce RPL", value="Elvanse", key="v09_mapping_query")
    matches = search_products(products, query, limit=100) if query.strip() else []
    if not matches:
        st.info("Nie znaleziono rekordu. Brak dopasowania nie potwierdza, że produkt jest poza zakresem prawnym.")
        return
    by_id = {str(item.get("product_id")): item for item in matches if str(item.get("product_id", "")).strip()}
    selected_id = st.selectbox("Wybierz konkretny rekord RPL", list(by_id), format_func=lambda product_id: _product_label(by_id[product_id]), key="v09_mapping_product")
    selected = by_id[selected_id]
    result = classify_product_substance(selected, mapping)
    st.write(f"**Nazwa:** {selected.get('name') or '—'} · **Składnik:** {selected.get('active_ingredient') or 'brak w źródle'} · **Moc:** {selected.get('strength') or '—'}")
    if result["matches"]:
        for candidate in result["matches"]:
            st.warning(f"Kandydat: {candidate.get('listed_name')} · grupa {candidate.get('group')} · pozycja {candidate.get('list_item')} · wymaga przeglądu")
            st.write(f"**Opis chemiczny w wykazie:** {candidate.get('chemical_description', '—')}")
            st.write(f"**Podstawa mapowania:** {candidate.get('legal_reference', '—')}")
            st.dataframe([{
                "Pole RPL": field,
                "Zapis źródłowy": value,
                "Metoda": "dokładny znormalizowany alias",
            } for field, value in candidate.get("matched_values", {}).items()], use_container_width=True, hide_index=True)
    else:
        st.info(result["reason"])
    st.caption(f"Migawka RPL: {metadata.get('source_snapshot_date', '—')} · wersja mapowania: {mapping.get('mapping_version', '—')}")
    legal_source = mapping.get("legal_source", {})
    st.markdown("#### Źródło wykazu")
    st.write(f"{legal_source.get('citation', '—')} · {legal_source.get('title', '')}")
    if legal_source.get("url"):
        st.link_button("Otwórz tekst wykazu", legal_source["url"])
    if legal_source.get("official_eli_url"):
        st.link_button("Otwórz kartę aktu w ELI", legal_source["official_eli_url"])
    counts = {
        "Wymagają przeglądu": sum(item.get("status") == "candidate_requires_expert_review" for item in mapping.get("candidates", [])),
        "Zatwierdzone": sum(item.get("status") == "approved" for item in mapping.get("candidates", [])),
    }
    st.dataframe([{"Status": label, "Liczba": value} for label, value in counts.items()], use_container_width=True, hide_index=True)
    st.caption("Brak pełnego pokrycia mapowań nie oznacza, że produkt nie jest objęty regulacją.")


def render_catalog_page(products: list[dict[str, Any]], mapping: dict[str, Any], metadata: dict[str, Any]) -> None:
    page_header(
        "Produkty i mapowania",
        "Wyszukiwanie migawki RPL oraz przejrzyste, dokładne dopasowanie aliasów kandydatów mapowania.",
    )
    product_tab, mapping_tab = st.tabs(["Identyfikacja produktu", "Klasyfikacja kandydująca"])
    with product_tab:
        _render_product_search(products, mapping)
    with mapping_tab:
        _render_mapping_lookup(products, mapping, metadata)
