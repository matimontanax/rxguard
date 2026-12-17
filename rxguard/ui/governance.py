from __future__ import annotations

import csv
import io
import json
from typing import Any

import streamlit as st

from ..catalog_audit import FIELD_LABELS, summarize_catalog
from ..rule_registry import get_status_counts
from .shared import page_header


def render_data_quality(products: list[dict[str, Any]]) -> None:
    page_header("Jakość danych RPL", "Sprawdzenie kompletności pól i identyfikatorów w lokalnej migawce.")
    st.caption("Raport opisuje obecność danych źródłowych. Nie ocenia aktualności ani prawdziwości wartości.")
    audit = summarize_catalog(products)
    columns = st.columns(3)
    columns[0].metric("Rekordy katalogu", f"{audit['total_records']:,}".replace(",", " "))
    columns[1].metric("Unikalne ID", f"{audit['unique_product_ids']:,}".replace(",", " "))
    columns[2].metric("Powtórzone ID", audit["duplicate_product_id_count"])
    if audit["records_without_product_id"]:
        st.warning(f"Rekordy bez ID produktu: {audit['records_without_product_id']}")
    if audit["duplicate_product_ids"]:
        st.warning("Wykryto powtórzone identyfikatory produktu.")
        st.write(audit["duplicate_product_ids"][:100])
    st.dataframe([{
        "Pole": row["label"],
        "Uzupełnione": row["present"],
        "Brakujące": row["missing"],
        "Kompletność": f"{row['completeness_pct']:.2f}%",
    } for row in audit["fields"]], use_container_width=True, hide_index=True)
    with st.expander("Pokaż rekordy z brakującym polem"):
        field = st.selectbox("Pole katalogu", list(FIELD_LABELS), format_func=lambda key: FIELD_LABELS[key])
        missing_ids = audit["missing_by_field"][field]
        st.write(f"Brak wartości: **{len(missing_ids)}**")
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\r\n")
        writer.writerow(["product_id", "missing_field"])
        writer.writerows((product_id, field) for product_id in missing_ids)
        st.download_button(
            "Pobierz listę braków CSV",
            output.getvalue().encode("utf-8-sig"),
            file_name=f"rxguard_missing_{field}.csv",
            mime="text/csv",
        )
        st.code("\n".join(missing_ids[:100]) if missing_ids else "Brak brakujących wartości.", language=None)


def render_rule_registry(registry: dict[str, Any], template: dict[str, Any], legal_sources: dict[str, Any]) -> None:
    page_header("Rejestr reguł i źródeł", "Podgląd reguł edukacyjnych oraz wskazanych źródeł prawnych.")
    st.warning(
        "Reguły pozostają w przeglądzie (`in_review`). Interfejs v0.9 nie ma operacji zatwierdzania reguł ani kandydatów.",
        icon="⚠️",
    )
    counts = get_status_counts(registry)
    columns = st.columns(3)
    columns[0].metric("Wszystkie reguły", len(registry.get("rules", [])))
    columns[1].metric("W przeglądzie", counts["in_review"])
    columns[2].metric("Zatwierdzone", counts["approved"])
    if registry.get("rules"):
        st.dataframe([{
            "ID": rule["rule_id"],
            "Reguła": rule["title"],
            "Status": rule["status"],
            "Podstawa": rule["legal_basis"],
            "Przypadki testowe": len(rule["test_case_ids"]),
        } for rule in registry["rules"]], use_container_width=True, hide_index=True)
        for rule in registry["rules"]:
            with st.expander(f"{rule.get('rule_id')} · {rule.get('title')}"):
                st.write(rule.get("description", ""))
                st.write(f"**Zakres:** {rule.get('scope', '—')}")
                st.write(f"**Podstawa:** {rule.get('legal_basis', '—')}")
                if rule.get("source_url"):
                    st.link_button("Otwórz źródło prawne", rule["source_url"])
                st.caption(f"Status: {rule.get('status')} · recenzent: {rule.get('reviewed_by') or 'nie wskazano'}")
                st.caption(rule.get("notes", ""))
    st.markdown("#### Schemat zarządzania")
    st.write("`draft` → `in_review` → `approved` → `suspended` / `retired`")
    st.caption("Status `approved` w danych wymaga podstawy, źródła, wskazanego eksperta, daty i przypadków testowych. Aplikacja nie zmienia statusu.")
    st.download_button(
        "Pobierz szablon reguły JSON",
        json.dumps(template, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name="rxguard_rule_template.json",
        mime="application/json",
    )
    st.markdown("### Źródła i planowane zmiany")
    for source in legal_sources.get("sources", []):
        with st.expander(f"{source.get('citation')} · {source.get('title')}"):
            st.write(source.get("use", ""))
            if source.get("entry_into_force"):
                st.write(f"**Wejście w życie:** {source['entry_into_force']}")
            if source.get("url"):
                st.link_button("Otwórz źródło", source["url"])
