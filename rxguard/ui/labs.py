from __future__ import annotations

from decimal import Decimal, InvalidOperation
import streamlit as st

from ..engine import check_declared_quantity
from ..prescription_rules import evaluate_controlled_prescription, status_label
from .shared import page_header


def render_demo_labs() -> None:
    page_header("Laboratorium demonstracyjne", "Zachowane narzędzia v0.8 do wybranych reguł formalnych i prostego porównania arytmetycznego.")
    st.warning("Używaj wyłącznie syntetycznych danych. To nie jest walidator prawdziwej recepty ani decyzja o jej realizacji.", icon="⚠️")
    rules_tab, arithmetic_tab = st.tabs(["Wybrane reguły formalne", "Test arytmetyczny"])
    with rules_tab:
        st.caption("Narzędzie pokazuje wstępne wyniki wybranych pól. Zakres produktu i okres stosowania trzeba wprowadzić ręcznie.")
        with st.form("v09_controlled_prescription_demo"):
            scope = st.selectbox(
                "Czy ręcznie potwierdzono, że preparat jest objęty tą regulacją?",
                ["unknown", "yes", "no"],
                format_func=lambda value: {"unknown": "Nie ustalono", "yes": "Tak — w demonstracji", "no": "Nie — w demonstracji"}[value],
            )
            group = st.selectbox("Grupa substancji (wymaga niezależnego potwierdzenia)", ["unknown", "I-N", "II-P", "other"])
            amount_basis = st.selectbox(
                "Sposób podania ilości",
                ["unknown", "total", "units_and_dose", "missing"],
                format_func=lambda value: {
                    "unknown": "Nie ustalono",
                    "total": "Ilość sumaryczna",
                    "units_and_dose": "Liczba jednostek + wielkość dawki",
                    "missing": "Nie podano żadnej z tych form",
                }[value],
            )
            prescription_form = st.radio("Postać recepty", ["electronic", "paper"], format_func=lambda value: "Elektroniczna" if value == "electronic" else "Papierowa", horizontal=True)
            amount_in_words = st.checkbox("Dla recepty papierowej: ilość podano słownie")
            columns = st.columns(2)
            special_count = columns[0].number_input("Liczba preparatów objętych regulacją", min_value=0, max_value=10, value=1, step=1)
            other_count = columns[1].number_input("Liczba innych produktów", min_value=0, max_value=20, value=0, step=1)
            dosage_option = st.selectbox("Czy podano sposób dawkowania?", ["unknown", "yes", "no"], format_func=lambda value: {"unknown": "Nie ustalono", "yes": "Tak", "no": "Nie"}[value])
            days_known = st.checkbox("Wprowadzam ręcznie zweryfikowany okres stosowania")
            days = st.number_input("Okres stosowania (dni)", min_value=1, max_value=365, value=30, step=1, disabled=not days_known)
            submitted = st.form_submit_button("Sprawdź wybrane pola", type="primary")
        if submitted:
            results = evaluate_controlled_prescription({
                "controlled_scope": scope,
                "controlled_group": group,
                "amount_basis": amount_basis,
                "prescription_form": prescription_form,
                "amount_written_in_words": amount_in_words,
                "special_preparations_count": int(special_count),
                "other_products_count": int(other_count),
                "dosage_present": {"unknown": None, "yes": True, "no": False}[dosage_option],
                "estimated_days": int(days) if days_known else None,
            })
            st.markdown("#### Wyniki wstępne")
            for result in results:
                with st.container(border=True):
                    st.markdown(f"**{result['rule_id']} · {result['title']}**")
                    status = result["status"]
                    label = status_label(status)
                    if status == "preliminary_pass":
                        st.success(label)
                    elif status == "potential_noncompliance":
                        st.error(label)
                    elif status == "needs_review":
                        st.warning(label)
                    else:
                        st.info(label)
                    st.write(result["explanation"])
                    st.caption(result["legal_basis"])
            st.info("Wyniki są wyłącznie wstępnym sprawdzeniem wybranych pól i nie potwierdzają prawidłowości całej recepty.")
        st.markdown("#### Zakres odłożony na przyszłość")
        st.write("§ 6 ust. 1 obejmuje alternatywnie ilość sumaryczną albo liczbę jednostek dawkowania wraz z wielkością dawki. Samo sprawdzenie tych pól nie obejmuje innych wymagań prawnych.")
        st.write("- Dalsze recepty i łączny okres stosowania wymagają historii recept i odrębnej weryfikacji.")
        st.write("- Ocena wystawienia recepty, pacjenta lub danych klinicznych pozostaje poza zakresem prototypu.")
        st.write("- Reguła najmniejszych opakowań wymaga wiarygodnych danych źródłowych i osobnego projektu.")

    with arithmetic_tab:
        st.caption("Porównanie matematyczne na sztucznych wartościach, bez interpretacji składu chemicznego lub prawa.")
        with st.form("v09_synthetic_quantity_check"):
            columns = st.columns(2)
            strength = columns[0].text_input("Testowa ilość na jednostkę (mg)", value="20")
            units = columns[1].text_input("Liczba jednostek testowych", value="30")
            declared = columns[0].text_input("Testowa ilość deklarowana (mg)", value="600")
            same_basis = columns[1].checkbox("Potwierdzam wspólną podstawę testu", value=True)
            submitted = st.form_submit_button("Sprawdź arytmetykę", type="primary")
        if submitted:
            if not same_basis:
                st.info("Porównanie pominięte: nie potwierdzono wspólnej podstawy testu.")
            else:
                try:
                    result = check_declared_quantity(
                        Decimal(strength.replace(",", ".")),
                        Decimal(units.replace(",", ".")),
                        Decimal(declared.replace(",", ".")),
                    )
                except (InvalidOperation, ValueError):
                    st.error("Wpisz poprawne dodatnie wartości liczbowe; liczba jednostek musi być całkowita.")
                else:
                    st.write(f"{result.strength_per_unit_mg} mg × {result.units_per_pack} = {result.calculated_total_mg} mg; deklaracja: {result.declared_total_mg} mg.")
                    if result.matches:
                        st.success("Wartości testowe są arytmetycznie zgodne.")
                    else:
                        st.warning("Wartości testowe są arytmetycznie rozbieżne.")
