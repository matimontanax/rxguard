from __future__ import annotations

from typing import Any

import streamlit as st

from .shared import metric_card, page_header, review_history_table


def render_dashboard(metrics: dict[str, Any], events: list[dict[str, Any]], audit_report: dict[str, Any]) -> None:
    page_header(
        "Przegląd projektu",
        "Podsumowanie kandydatów mapowania, rekomendacji, brakujących dowodów i aktywności w lokalnym dzienniku.",
    )
    row_one = st.columns(3)
    metric_card(row_one[0], "Wszyscy kandydaci", metrics["all_candidates"], "Wpisy konfigurowane do weryfikacji")
    metric_card(row_one[1], "Oczekują na pierwszą recenzję", metrics["pending_reviews"], "Bez zapisanej rekomendacji")
    metric_card(row_one[2], "Sprawy z brakującymi dowodami", metrics["needs_more_evidence"], "Brak typu oficjalnego/pomocniczego lub żądanie dowodów")

    row_two = st.columns(2)
    metric_card(row_two[0], "Rekomendacje pozytywne", metrics["positive_recommendations"], "Łączna liczba wpisów w historii")
    metric_card(row_two[1], "Rekomendacje negatywne", metrics["negative_recommendations"], "Łączna liczba wpisów w historii")

    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("Aktywność recenzentów")
        activity = metrics["reviewer_activity"]
        if activity:
            chart_rows = [{"Recenzent – kod ręczny": row["reviewer_code"], "Liczba rekomendacji": row["recommendations"]} for row in activity]
            st.bar_chart(chart_rows, x="Recenzent – kod ręczny", y="Liczba rekomendacji", use_container_width=True)
            st.dataframe([
                {
                    "Kod ręczny": row["reviewer_code"],
                    "Rekomendacje": row["recommendations"],
                    "Ostatnia aktywność UTC": row["last_activity_utc"],
                }
                for row in activity
            ], use_container_width=True, hide_index=True)
            st.caption("Statystyka opisuje wpisane kody, a nie zweryfikowane osoby.")
        else:
            st.info("Aktywność pojawi się po zapisaniu pierwszej rekomendacji.")
    with right:
        st.subheader("Stan dziennika audytowego")
        if audit_report.get("valid"):
            st.success(f"Łańcuch jest spójny · {audit_report.get('event_count', 0)} wpisów")
            if audit_report.get("checkpoint_present"):
                st.caption("Punkt kontrolny jest zgodny z końcem dziennika.")
            else:
                st.warning("Dziennik nie ma punktu kontrolnego; kontrola nie wykrywa skrócenia jego końca.")
        else:
            st.error("Wykryto problem z integralnością. Zapisywanie nowych wpisów jest zablokowane.")
            st.caption(str(audit_report.get("reason", "Nieznany problem")))
        st.write("**Końcowy SHA-256:**")
        st.code(str(audit_report.get("head_hash", "—")), language=None)
        st.caption("Punkt kontrolny jest lokalnym plikiem pomocniczym. Nie jest podpisem ani odpornym na celową manipulację poświadczeniem.")

    st.markdown("### Bramka aktywacji produkcyjnej")
    gate = st.columns(3)
    gate[0].metric("Mapowania zatwierdzone", metrics["approved_mappings"])
    gate[1].metric("Uwierzytelnianie recenzentów", "Niedostępne")
    gate[2].metric("Reguły decyzyjne aktywne", "0")
    st.error("Aktywacja produkcyjna pozostaje zablokowana. Rekomendacje nie zmieniają statusów ani nie uruchamiają reguł.")

    st.subheader("Ostatnie rekomendacje")
    review_history_table(events)
