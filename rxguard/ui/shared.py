from __future__ import annotations

from typing import Any

import streamlit as st

from ..evidence_manager import EVIDENCE_TYPE_LABELS, evidence_completeness
from ..review_workflow import outcome_label, role_label


def page_header(title: str, description: str, *, eyebrow: str = "RXGUARD · PROFESSIONAL REVIEW") -> None:
    st.caption(eyebrow)
    st.title(title)
    st.caption(description)


def metric_card(column: Any, label: str, value: Any, note: str = "") -> None:
    with column.container(border=True):
        st.metric(label, value)
        if note:
            st.caption(note)


def candidate_option(candidate: dict[str, Any]) -> str:
    return (
        f"{candidate.get('listed_name', 'Kandydat')} · grupa {candidate.get('group', '—')} · "
        f"poz. {candidate.get('list_item', '—')} · {candidate.get('candidate_id', '')}"
    )


def evidence_table(sources: list[dict[str, Any]]) -> None:
    if not sources:
        st.info("Nie dodano jeszcze źródeł dowodowych dla tego kandydata.")
        return
    st.dataframe([
        {
            "Typ": EVIDENCE_TYPE_LABELS.get(str(source.get("source_type", "")), "Nieznany"),
            "Dokument": source.get("document_name", ""),
            "URL": source.get("url", ""),
            "Data dostępu": source.get("access_date", ""),
            "Opis": source.get("description", ""),
        }
        for source in sources
    ], use_container_width=True, hide_index=True)
    report = evidence_completeness(sources)
    if report["complete"]:
        st.success("Jest co najmniej jedno źródło oficjalne i jedno źródło pomocnicze.")
    else:
        labels = {"official": "oficjalnego", "supporting": "pomocniczego"}
        st.warning("Brakuje źródła " + " oraz ".join(labels.get(kind, kind) for kind in report["missing_types"]) + ".")


def legacy_evidence_panel(candidate: dict[str, Any]) -> None:
    references = candidate.get("evidence", [])
    if not references:
        return
    with st.expander("Referencje zachowane z danych v0.8"):
        st.dataframe([{
            "Rodzaj": item.get("type", ""),
            "Zapis źródłowy": item.get("value", ""),
            "Opis źródła": item.get("source", ""),
        } for item in references], use_container_width=True, hide_index=True)
        st.caption("Te referencje pozostają w pierwotnym pliku mapowania. Nie mają kompletu URL i daty dostępu, więc nie są liczone jako wpisy Menedżera dowodów.")


def review_history_table(events: list[dict[str, Any]]) -> None:
    reviews = [event for event in events if event.get("event_type") == "mapping_review_recommendation_recorded"]
    if not reviews:
        st.caption("Brak wcześniejszych rekomendacji.")
        return
    st.dataframe([
        {
            "Data UTC": event.get("created_at_utc", ""),
            "Recenzent – kod ręczny": event.get("reviewer_code", ""),
            "Rola deklarowana": role_label(event.get("reviewer_role", "")),
            "Rekomendacja": outcome_label(event.get("review_outcome", "")),
            "Dowody powiązane": len(event.get("evidence_ids", [])),
            "Wpis": event.get("event_id", ""),
        }
        for event in reversed(reviews)
    ], use_container_width=True, hide_index=True)
    st.caption("Kody i role są wpisywane ręcznie. Prototyp nie uwierzytelnia recenzentów ani ich kwalifikacji.")

