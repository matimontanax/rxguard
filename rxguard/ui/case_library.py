from __future__ import annotations

from typing import Any

import streamlit as st

from ..case_library import run_case, run_case_suite, status_label
from .shared import page_header


def _render_result_rows(results: list[dict[str, Any]]) -> None:
    if not results:
        st.info("Brak wyników do pokazania.")
        return
    passed = sum(bool(result["passed"]) for result in results)
    failed = len(results) - passed
    cols = st.columns(3)
    cols[0].metric("Przypadki uruchomione", len(results))
    cols[1].metric("Zgodne z oczekiwaniem testowym", passed)
    cols[2].metric("Różnice do sprawdzenia", failed)
    if failed:
        st.error("Wynik evaluator’a różni się od oczekiwanego statusu w bibliotece.")
    else:
        st.success("Wyniki odpowiadają oczekiwanym statusom zapisanym w przypadkach.")
    st.dataframe([{
        "ID przypadku": result["case_id"],
        "Reguła": result["rule_id"],
        "Oczekiwany status": status_label(result["expected_status"]),
        "Otrzymany status": status_label(result["actual_status"]),
        "Zgodność testowa": "Tak" if result["passed"] else "Nie",
    } for result in results], use_container_width=True, hide_index=True)
    with st.expander("Szczegóły wyników"):
        for result in results:
            st.markdown(f"#### {result['case_id']} · {result['rule_id']}")
            st.write(result["explanation"])
            st.caption(result["legal_basis"])


def render_case_library(library: dict[str, Any]) -> None:
    page_header(
        "Biblioteka przypadków testowych",
        "Uruchamiaj syntetyczne scenariusze przeciwko obecnemu evaluatorowi demonstracyjnemu.",
    )
    st.warning(
        "W bibliotece są wyłącznie sztuczne pola testowe. Zgodność z oczekiwanym wynikiem sprawdza działanie kodu, "
        "nie poprawność wykładni prawnej, recepty ani mapowania. Nie wpisuj tu danych pacjentów.",
        icon="⚠️",
    )
    st.caption(
        f"Wersja biblioteki: {library['library_version']} · Przypadków: {len(library['cases'])} · "
        "Widok jest tylko do odczytu. Uruchomienie nie zmienia reguł, mapowań ani dziennika recenzji."
    )
    st.dataframe([{
        "ID przypadku": case["case_id"],
        "Reguła": case["rule_id"],
        "Scenariusz": case["title"],
        "Oczekiwany status evaluator’a": status_label(case["expected_status"]),
        "Migawka prawna": case["law_snapshot_date"],
    } for case in library["cases"]], use_container_width=True, hide_index=True)

    case_by_id = {case["case_id"]: case for case in library["cases"]}
    selected_id = st.selectbox(
        "Szczegóły przypadku",
        list(case_by_id),
        format_func=lambda case_id: f"{case_id} · {case_by_id[case_id]['title']}",
    )
    selected = case_by_id[selected_id]
    with st.expander("Pokaż syntetyczne wejście", expanded=False):
        st.json(selected["inputs"], expanded=True)
        st.caption("To wejście jest fikcyjnym zestawem wartości do testu, nie przykładem prawdziwej recepty.")

    single_col, suite_col = st.columns(2)
    if single_col.button("Uruchom wybrany przypadek", type="primary"):
        _render_result_rows([run_case(selected)])
    if suite_col.button("Uruchom całą bibliotekę"):
        summary = run_case_suite(library["cases"])
        _render_result_rows(summary["results"])
