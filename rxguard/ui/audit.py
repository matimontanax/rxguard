from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st

from ..exports import create_audit_jsonl_export
from .shared import page_header


def _event_summary(event: dict[str, Any]) -> str:
    event_type = event.get("event_type", "")
    if event_type == "mapping_review_recommendation_recorded":
        return f"{event.get('reviewer_code', '')} · {event.get('review_outcome', '')}"
    if event_type in {"evidence_source_added", "evidence_source_updated"}:
        return str((event.get("evidence_after") or {}).get("document_name", ""))
    return str(event_type)


def render_audit_dashboard(
    *,
    events: list[dict[str, Any]],
    audit_report: dict[str, Any],
    review_log_path: Path,
) -> None:
    page_header(
        "Audyt integralności",
        "Kontrola łańcucha SHA-256, końcowego punktu kontrolnego oraz lokalnej historii rekomendacji i źródeł.",
    )
    left, middle, right = st.columns(3)
    left.metric("Wpisy sprawdzone", audit_report.get("checked_events", 0))
    middle.metric("Punkt kontrolny", "Obecny" if audit_report.get("checkpoint_present") else "Brak")
    right.metric("Stan integralności", "Spójny" if audit_report.get("valid") else "Problem")
    if audit_report.get("valid"):
        st.success(audit_report.get("reason", "Łańcuch jest spójny."))
        if not audit_report.get("checkpoint_present"):
            st.warning(
                "Dziennik jest spójny wewnętrznie, ale nie ma punktu kontrolnego. "
                "Zmiana lub usunięcie wpisu w środku zwykle narusza łańcuch; ucięcia samego końca nie da się wykryć bez punktu kontrolnego."
            )
        else:
            st.caption("Porównano liczbę wpisów i końcowy skrót z lokalnym punktem kontrolnym.")
    else:
        problem = audit_report.get("problem_event")
        if problem:
            message = f"Wykryto niezgodność przy wpisie {problem}: {audit_report.get('reason', 'Nieznany problem')}"
        else:
            message = f"Wykryto problem z integralnością: {audit_report.get('reason', 'Nieznany problem')}"
        st.error(
            message
        )
        st.warning("Nie dopisuj rekomendacji ani zmian dowodów, dopóki dziennik nie zostanie sprawdzony.")

    st.markdown("#### Końcowy hash SHA-256")
    st.code(str(audit_report.get("head_hash", "—")), language=None)
    st.caption(
        "Punkt kontrolny jest przechowywany lokalnie obok dziennika. Pomaga wykryć przypadkowe skrócenie pliku, "
        "ale nie chroni przed celową podmianą dziennika i punktu kontrolnego na wzajemnie zgodną parę."
    )

    st.markdown("### Wizualizacja dziennika")
    if events:
        rows = [{
            "Data UTC": event.get("created_at_utc", ""),
            "Typ zdarzenia": event.get("event_type", ""),
            "Kandydat": event.get("candidate_id", ""),
            "Opis": _event_summary(event),
            "Poprzedni hash": str(event.get("previous_event_hash", ""))[:16] + "…",
            "Hash wpisu": str(event.get("event_hash", ""))[:16] + "…",
        } for event in reversed(events)]
        st.dataframe(rows, use_container_width=True, hide_index=True)
        with st.expander("Pokaż pełne wpisy JSON"):
            for event in reversed(events):
                st.json(event, expanded=False)
    else:
        st.info("Dziennik nie zawiera jeszcze zdarzeń.")

    st.markdown("### Eksport i ponowna kontrola")
    if audit_report.get("valid"):
        exported = create_audit_jsonl_export(events, audit_report)
        if exported["manifest"]["integrity_after_export"]:
            st.success(
                "Eksport JSONL został ponownie odczytany i sprawdzony. "
                f"Wpisy: {exported['manifest']['event_count']} · SHA-256 pliku: {exported['manifest']['sha256_of_exported_jsonl']}"
            )
        st.download_button(
            "Pobierz sprawdzony dziennik JSONL",
            data=exported["content"].encode("utf-8"),
            file_name="rxguard_mapping_review_events.jsonl",
            mime="application/x-ndjson",
        )
        st.download_button(
            "Pobierz manifest integralności",
            data=json.dumps(exported["manifest"], ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="rxguard_mapping_review_events.integrity.json",
            mime="application/json",
        )
    elif review_log_path.exists() and review_log_path.is_file():
        st.download_button(
            "Pobierz surowy JSONL do analizy",
            data=review_log_path.read_bytes(),
            file_name="rxguard_mapping_review_events_forensic.jsonl",
            mime="application/x-ndjson",
        )

