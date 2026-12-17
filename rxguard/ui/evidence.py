from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st

from ..evidence_manager import (
    EVIDENCE_TYPE_LABELS,
    evidence_completeness,
    get_current_evidence,
    get_evidence_history,
    save_evidence_source,
)
from .shared import candidate_option, evidence_table, legacy_evidence_panel, page_header


def _source_form_fields(prefix: str, source: dict[str, Any] | None = None) -> tuple[str, str, date, str, str, str]:
    source = source or {}
    document_name = st.text_input("Nazwa dokumentu", value=str(source.get("document_name", "")), key=f"{prefix}_name")
    url = st.text_input("Adres URL", value=str(source.get("url", "")), key=f"{prefix}_url")
    try:
        current_date = date.fromisoformat(str(source.get("access_date", ""))) if source.get("access_date") else date.today()
    except ValueError:
        current_date = date.today()
    access_date = st.date_input("Data dostępu", value=current_date, key=f"{prefix}_date")
    description = st.text_area("Opis i znaczenie źródła (maks. 3000 znaków)", value=str(source.get("description", "")), key=f"{prefix}_description")
    type_keys = ["official", "supporting"]
    default_type = str(source.get("source_type", "official"))
    source_type = st.selectbox(
        "Rodzaj źródła",
        type_keys,
        index=type_keys.index(default_type) if default_type in type_keys else 0,
        format_func=lambda value: EVIDENCE_TYPE_LABELS[value],
        key=f"{prefix}_type",
    )
    changed_by = st.text_input("Kod osoby zapisującej (opcjonalny, ręczny)", key=f"{prefix}_changed_by")
    return document_name, url, access_date, description, source_type, changed_by


def render_evidence_manager(
    *,
    candidates: list[dict[str, Any]],
    events: list[dict[str, Any]],
    review_log_path: Path,
    audit_report: dict[str, Any],
) -> None:
    page_header(
        "Menedżer dowodów",
        "Dodawaj źródła oficjalne i pomocnicze. Zmiany są dopisywane do historii audytowej, a wcześniejsze wersje pozostają widoczne.",
    )
    st.caption("Kompletność oznacza obecność co najmniej jednego źródła każdego typu. Nie jest oceną prawdziwości ani wystarczalności merytorycznej.")
    if not candidates:
        st.info("Brak skonfigurowanych kandydatów.")
        return
    by_id = {str(item.get("candidate_id", "")): item for item in candidates}
    selected_id = st.selectbox("Kandydat", list(by_id), format_func=lambda candidate_id: candidate_option(by_id[candidate_id]))
    current = get_current_evidence(events, selected_id)
    completeness = evidence_completeness(current)
    counts = st.columns(3)
    counts[0].metric("Zapisane źródła", completeness["source_count"])
    counts[1].metric("Oficjalne", completeness["counts"]["official"])
    counts[2].metric("Pomocnicze", completeness["counts"]["supporting"])
    evidence_table(current)
    legacy_evidence_panel(by_id[selected_id])

    if not audit_report.get("valid"):
        st.error("Dziennik jest niespójny. Zmiany źródeł są zablokowane, aby chronić historię.")
    else:
        st.markdown("### Dodaj źródło")
        with st.form(f"add_evidence_{selected_id}", clear_on_submit=True):
            fields = _source_form_fields(f"add_{selected_id}")
            added = st.form_submit_button("Dodaj źródło do dziennika", type="primary")
        if added:
            try:
                event = save_evidence_source(
                    str(review_log_path),
                    candidate_id=selected_id,
                    document_name=fields[0],
                    url=fields[1],
                    access_date=fields[2].isoformat(),
                    description=fields[3],
                    source_type=fields[4],
                    changed_by=fields[5],
                )
            except (OSError, TimeoutError, ValueError) as exc:
                st.error(f"Nie dodano źródła: {exc}")
            else:
                st.success(f"Źródło dopisano jako zdarzenie {event['event_id']}.")
                st.rerun()

        if current:
            st.markdown("### Zmień metadane źródła")
            source_by_id = {str(item["evidence_id"]): item for item in current}
            selected_evidence_id = st.selectbox(
                "Wybierz źródło do aktualizacji",
                list(source_by_id),
                format_func=lambda evidence_id: source_by_id[evidence_id].get("document_name", evidence_id),
            )
            selected_source = source_by_id[selected_evidence_id]
            with st.form(f"edit_evidence_{selected_evidence_id}"):
                fields = _source_form_fields(f"edit_{selected_evidence_id}", selected_source)
                updated = st.form_submit_button("Zapisz nową wersję metadanych")
            if updated:
                try:
                    event = save_evidence_source(
                        str(review_log_path),
                        candidate_id=selected_id,
                        document_name=fields[0],
                        url=fields[1],
                        access_date=fields[2].isoformat(),
                        description=fields[3],
                        source_type=fields[4],
                        evidence_id=selected_evidence_id,
                        changed_by=fields[5],
                    )
                except (OSError, TimeoutError, ValueError) as exc:
                    st.error(f"Nie zapisano zmiany: {exc}")
                else:
                    st.success(f"Nowa wersja dopisana do historii zdarzeń {event['event_id']}.")
                    st.rerun()

    st.markdown("### Historia zmian źródeł")
    history = get_evidence_history(events, selected_id)
    if history:
        st.dataframe([{
            "Data UTC": event.get("created_at_utc", ""),
            "Zmiana": "Dodanie" if event.get("event_type") == "evidence_source_added" else "Aktualizacja",
            "Dokument": (event.get("evidence_after") or {}).get("document_name", ""),
            "Rodzaj": EVIDENCE_TYPE_LABELS.get((event.get("evidence_after") or {}).get("source_type", ""), "—"),
            "Zapisujący – kod ręczny": event.get("changed_by", ""),
            "ID zdarzenia": event.get("event_id", ""),
        } for event in reversed(history)], use_container_width=True, hide_index=True)
    else:
        st.caption("Nie zapisano jeszcze historii źródeł dla tego kandydata.")
    st.caption("Źródła można zaktualizować, lecz nie usuwa się ich z historii. Kody osób są ręczne i nie potwierdzają tożsamości.")
