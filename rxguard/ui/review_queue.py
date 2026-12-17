from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from ..review_analytics import filter_candidate_rows
from ..review_workflow import append_review_event, make_review_event, outcome_label, role_label
from .shared import candidate_option, evidence_table, legacy_evidence_panel, page_header, review_history_table


def render_review_queue(
    *,
    candidates: list[dict[str, Any]],
    candidate_rows: list[dict[str, Any]],
    events: list[dict[str, Any]],
    mapping: dict[str, Any],
    metadata: dict[str, Any],
    review_log_path: Path,
    audit_report: dict[str, Any],
) -> None:
    page_header(
        "Kolejka recenzji",
        "Przeglądaj wszystkich kandydatów, zakres rekordów RPL i wcześniejsze rekomendacje. Każdy zapis pozostaje rekomendacją.",
    )
    st.info(
        "Kod i rola recenzenta są wpisywane ręcznie. Aplikacja nie uwierzytelnia osób, nie zmienia statusu mapowania "
        "i nie zatwierdza kandydatów.",
        icon="🔒",
    )

    aliases = sorted({alias for row in candidate_rows for alias in [row["listed_name"], *row["aliases"]] if alias}, key=str.casefold)
    status_options = {
        "Wszystkie statusy": "",
        "Oczekuje na recenzję": "awaiting_review",
        "Wymaga dodatkowych dowodów": "needs_more_evidence",
        "Rekomendacja pozytywna": "supports_candidate",
        "Rekomendacja negatywna": "does_not_support_candidate",
    }
    search = st.text_input("Szukaj nazwy produktu lub substancji czynnej", placeholder="Np. Elvanse, lisdeksamfetamina")
    filters = st.columns(3)
    substance_value = filters[0].selectbox("Substancja", ["Wszystkie"] + aliases)
    product_value = filters[1].text_input("Produkt lub ID RPL", placeholder="Nazwa produktu, składnik lub ID")
    status_label = filters[2].selectbox("Status recenzji", list(status_options))
    filtered = filter_candidate_rows(
        candidate_rows,
        search_query=search,
        substance_filter="" if substance_value == "Wszystkie" else substance_value,
        product_filter=product_value,
        status_filter=status_options[status_label],
    )

    st.caption(f"Kandydatów w kolejce: {len(filtered)} z {len(candidates)}")
    table_rows = [{
        "Kandydat": row["listed_name"],
        "Alias(y) RPL": "; ".join(row["aliases"]),
        "Grupa": row["group"],
        "Pozycja": row["list_item"],
        "Rekomendacja": row["latest_outcome_label"],
        "Status recenzji": row["review_status_label"],
        "Rekordy RPL": row["product_count"],
        "Dowody": row["evidence_status_label"],
    } for row in filtered]
    if table_rows:
        st.dataframe(table_rows, use_container_width=True, hide_index=True)
        st.caption("Kolumny tabeli można sortować. Filtry i wyszukiwanie znajdują się powyżej.")
        selected_id = st.selectbox(
            "Otwórz szczegóły kandydata",
            [row["candidate_id"] for row in filtered],
            format_func=lambda candidate_id: candidate_option(next(row for row in candidates if str(row.get("candidate_id")) == candidate_id)),
        )
        detail = next(row for row in filtered if row["candidate_id"] == selected_id)
        candidate = next(row for row in candidates if str(row.get("candidate_id")) == selected_id)
        st.markdown("### Szczegóły kandydata")
        stat_cols = st.columns(4)
        stat_cols[0].metric("Proponowana grupa", detail["group"] or "—")
        stat_cols[1].metric("Pozycja wykazu", detail["list_item"] or "—")
        stat_cols[2].metric("Produkty RPL z aliasem", detail["product_count"])
        stat_cols[3].metric("Rekomendacje historyczne", detail["recommendation_count"])
        st.write(f"**Nazwa w wykazie:** {candidate.get('listed_name', '—')}")
        st.write(f"**Alias(y) RPL:** {', '.join(candidate.get('rpl_exact_aliases', [])) or '—'}")
        st.write(f"**Podstawa:** {candidate.get('legal_reference', '—')}")
        st.write(f"**Wersja mapowania:** {mapping.get('mapping_version', '—')} · **Migawka RPL:** {metadata.get('source_snapshot_date', '—')}")
        st.caption(candidate.get("approval_scope", ""))
        if detail["products"]:
            st.markdown("#### Pasujące rekordy RPL")
            st.dataframe([{
                "ID produktu": item.get("product_id", ""),
                "Nazwa produktu": item.get("name", ""),
                "Substancja czynna": item.get("active_ingredient", ""),
                "Moc": item.get("strength", ""),
                "Postać": item.get("dosage_form", ""),
            } for item in detail["products"][:100]], use_container_width=True, hide_index=True)
            if len(detail["products"]) > 100:
                st.caption("Lista ograniczona do 100 wierszy; pełny zakres ID zostanie zapisany w rekomendacji.")
        else:
            st.warning("Nie znaleziono produktu RPL o dokładnym aliasie tego kandydata.")

        st.markdown("#### Dowody powiązane z kandydatem")
        evidence_table(detail["evidence"])
        legacy_evidence_panel(candidate)
        selected_events = [event for event in events if event.get("candidate_id") == selected_id]
        st.markdown("#### Historia wcześniejszych rekomendacji")
        review_history_table(selected_events)

        st.markdown("#### Zapis rekomendacji")
        if not audit_report.get("valid"):
            st.error("Dziennik jest niespójny. Formularz zapisu pozostaje zablokowany, aby nie dopisywać do uszkodzonej historii.")
        else:
            evidence_by_id = {str(item["evidence_id"]): item for item in detail["evidence"]}
            with st.form(f"review_form_{selected_id}"):
                reviewer_code = st.text_input("Kod recenzenta (etykieta ręczna)", placeholder="TEST-FARM-01")
                role = st.selectbox(
                    "Deklarowana rola",
                    ["pharmacist", "physician", "lawyer", "regulatory_specialist", "other"],
                    format_func=role_label,
                )
                organisation = st.text_input("Organizacja (opcjonalnie)")
                outcome = st.radio(
                    "Rekomendacja",
                    ["supports_candidate", "needs_more_evidence", "does_not_support_candidate"],
                    format_func=outcome_label,
                )
                sources_checked = st.multiselect(
                    "Sprawdzone źródła i zagadnienia",
                    [
                        "rpl_record: rekord produktu i alias RPL",
                        "legal_list: pozycja wykazu i grupa",
                        "chemical_identity: nazewnictwo i tożsamość chemiczna",
                        "group_note: uwagi końcowe do grupy",
                        "scope: zakres mapowania i produkty objęte zakresem",
                        "tests: przypadki testowe wariantów produktu",
                    ],
                )
                evidence_ids = st.multiselect(
                    "Źródła dowodowe użyte w rekomendacji",
                    list(evidence_by_id),
                    format_func=lambda evidence_id: evidence_by_id[evidence_id].get("document_name", evidence_id),
                )
                review_notes = st.text_area("Uzasadnienie (20–5000 znaków)", height=120)
                confirm = st.checkbox("Potwierdzam, że wpis jest wyłącznie rekomendacją i nie zatwierdza mapowania.")
                submitted = st.form_submit_button("Dopisz rekomendację do dziennika", type="primary")
            if submitted:
                if not confirm:
                    st.error("Zaznacz potwierdzenie ograniczeń prototypu.")
                else:
                    try:
                        event = make_review_event(
                            candidate=candidate,
                            product_ids=[str(item.get("product_id", "")) for item in detail["products"]],
                            reviewer_code=reviewer_code,
                            reviewer_role=role,
                            organisation=organisation,
                            outcome=outcome,
                            sources_checked=sources_checked,
                            review_notes=review_notes,
                            mapping_version=str(mapping.get("mapping_version", "unknown")),
                            source_snapshot_date=str(metadata.get("source_snapshot_date", "unknown")),
                            evidence_ids=evidence_ids,
                            available_evidence_ids=list(evidence_by_id),
                        )
                        saved = append_review_event(review_log_path, event)
                    except (OSError, TimeoutError, ValueError) as exc:
                        st.error(f"Nie zapisano rekomendacji: {exc}")
                    else:
                        st.success("Rekomendację dopisano. Status kandydata, reguły i decyzje receptowe nie zostały zmienione.")
                        st.caption(f"Wpis {saved['event_id']} · SHA-256 {saved['event_hash'][:16]}…")
                        st.rerun()
    else:
        st.info("Żaden kandydat nie spełnia wybranych filtrów.")
