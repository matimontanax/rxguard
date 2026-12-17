from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st

from ..exports import (
    create_audit_jsonl_export,
    export_candidates_csv,
    export_evidence_history_csv,
    export_full_json,
    export_review_history_csv,
    export_verification_report_csv,
)
from .shared import page_header


def render_export_center(
    *,
    candidates: list[dict[str, Any]],
    products: list[dict[str, Any]],
    events: list[dict[str, Any]],
    metadata: dict[str, Any],
    rules: dict[str, Any],
    legal_sources: dict[str, Any],
    audit_report: dict[str, Any],
    review_log_path: Path,
) -> None:
    page_header(
        "Centrum eksportu",
        "Pobieraj raporty kandydatów, historię rekomendacji i dowodów, listę spraw do weryfikacji oraz dane JSON.",
    )
    st.caption("Eksport zawiera dane z lokalnej migawki i dziennika. Nie jest decyzją prawną ani potwierdzeniem tożsamości recenzentów.")

    st.markdown("### Raporty CSV")
    report_cols = st.columns(2)
    with report_cols[0]:
        st.download_button(
            "Raport kandydatów CSV",
            export_candidates_csv(candidates, products, events).encode("utf-8-sig"),
            file_name="rxguard_candidates.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.download_button(
            "Historia rekomendacji CSV",
            export_review_history_csv(events).encode("utf-8-sig"),
            file_name="rxguard_review_history.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with report_cols[1]:
        st.download_button(
            "Kandydaci wymagający weryfikacji CSV",
            export_verification_report_csv(candidates, products, events).encode("utf-8-sig"),
            file_name="rxguard_candidates_requiring_verification.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.download_button(
            "Historia zmian dowodów CSV",
            export_evidence_history_csv(events).encode("utf-8-sig"),
            file_name="rxguard_evidence_history.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown("### Eksport dziennika audytowego")
    if audit_report.get("valid"):
        audit_export = create_audit_jsonl_export(events, audit_report)
        st.success(
            "Kontrola po serializacji zakończona: "
            f"{'spójny' if audit_export['manifest']['integrity_after_export'] else 'wymaga sprawdzenia'} · "
            f"{audit_export['manifest']['event_count']} wpisów · SHA-256 {audit_export['manifest']['sha256_of_exported_jsonl']}"
        )
        audit_cols = st.columns(2)
        audit_cols[0].download_button(
            "Pobierz dziennik JSONL",
            audit_export["content"].encode("utf-8"),
            file_name="rxguard_mapping_review_events.jsonl",
            mime="application/x-ndjson",
            use_container_width=True,
        )
        audit_cols[1].download_button(
            "Pobierz manifest kontroli JSON",
            json.dumps(audit_export["manifest"], ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="rxguard_mapping_review_events.integrity.json",
            mime="application/json",
            use_container_width=True,
        )
    else:
        st.error("Dziennik nie przechodzi kontroli. Zapisy są zablokowane; poniżej można pobrać surowy plik do analizy.")
        if review_log_path.exists() and review_log_path.is_file():
            st.download_button(
                "Pobierz surowy JSONL do analizy",
                review_log_path.read_bytes(),
                file_name="rxguard_mapping_review_events_forensic.jsonl",
                mime="application/x-ndjson",
            )

    st.markdown("### Pełny eksport danych JSON")
    st.write("Obejmuje migawkę RPL, kandydatów mapowania, rejestr reguł, źródła prawne i lokalną historię audytową.")
    export_key = f"rxguard_json_export_{len(events)}_{len(products)}"
    if st.button("Przygotuj pełny JSON", type="secondary"):
        st.session_state[export_key] = export_full_json(
            products=products,
            candidates=candidates,
            events=events,
            metadata=metadata,
            rules=rules,
            legal_sources=legal_sources,
        )
    if export_key in st.session_state:
        st.download_button(
            "Pobierz pełny JSON",
            st.session_state[export_key].encode("utf-8"),
            file_name="rxguard_v0.9.1_export.json",
            mime="application/json",
        )
