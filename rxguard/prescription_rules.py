"""Narrow, transparent demo checks based on selected Polish prescription rules.

All checks are preliminary and remain subject to expert review. This module
never decides whether a prescription can be dispensed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


STATUS_PRELIMINARY = "preliminary_pass"
STATUS_POTENTIAL = "potential_noncompliance"
STATUS_REVIEW = "needs_review"
STATUS_NA = "not_applicable"


@dataclass(frozen=True)
class RuleResult:
    rule_id: str
    title: str
    status: str
    explanation: str
    legal_basis: str


CONTROLLED_GROUPS_FOR_90_DAY_RULE = {"I-N", "II-P"}


def _result(rule_id: str, title: str, status: str, explanation: str, basis: str) -> dict[str, str]:
    return RuleResult(rule_id, title, status, explanation, basis).__dict__


def evaluate_controlled_prescription(data: dict[str, Any]) -> list[dict[str, str]]:
    """Evaluate only the narrow information elements in §§ 6-7.

    `controlled_scope` must be supplied by a human in this demo. RPL and ATC
    fields are not sufficient by themselves to establish legal classification.
    `estimated_days` is an operator-entered value and is not calculated here.
    """
    results: list[dict[str, str]] = []
    scope = data.get("controlled_scope", "unknown")
    amount_basis = data.get("amount_basis", "unknown")
    prescription_form = data.get("prescription_form", "electronic")
    written_in_words = bool(data.get("amount_written_in_words", False))
    special_count = int(data.get("special_preparations_count", 0))
    other_count = int(data.get("other_products_count", 0))
    group = data.get("controlled_group", "unknown")
    dosage_present = data.get("dosage_present")
    estimated_days = data.get("estimated_days")

    # § 6 ust. 1 — one of two alternative ways of indicating the quantity.
    if scope == "no":
        results.append(_result(
            "RPSY-006-001", "Sposób podania ilości — § 6 ust. 1", STATUS_NA,
            "Użytkownik oznaczył preparat jako pozostający poza zakresem tej regulacji. RxGuard nie zweryfikował tej klasyfikacji.",
            "Rozporządzenie Ministra Zdrowia z 11.09.2006 r., tekst jednolity Dz.U. 2025 poz. 1678, § 6 ust. 1.",
        ))
    elif scope != "yes":
        results.append(_result(
            "RPSY-006-001", "Sposób podania ilości — § 6 ust. 1", STATUS_REVIEW,
            "Nie potwierdzono, czy preparat zawiera środek odurzający lub substancję psychotropową. Najpierw trzeba ustalić zakres prawny produktu.",
            "Rozporządzenie Ministra Zdrowia z 11.09.2006 r., tekst jednolity Dz.U. 2025 poz. 1678, § 6 ust. 1.",
        ))
    else:
        amount_ok = amount_basis in {"total", "units_and_dose"}
        if amount_basis == "unknown":
            status = STATUS_REVIEW
            explanation = "Nie ustalono, w jaki sposób ilość została podana. Potrzebna jest kontrola danych recepty."
        elif not amount_ok:
            status = STATUS_POTENTIAL
            explanation = "Nie wskazano żadnej z dwóch form przewidzianych w § 6 ust. 1: ilości sumarycznej albo ilości jednostek dawkowania wraz z wielkością dawki."
        elif prescription_form == "paper" and not written_in_words:
            status = STATUS_POTENTIAL
            explanation = "Dla recepty papierowej ilość, o której mowa w § 6 ust. 1, podaje się słownie. W danych testowych nie potwierdzono zapisu słownego."
        else:
            status = STATUS_PRELIMINARY
            if amount_basis == "total":
                representation = "podano ilość sumaryczną"
            else:
                representation = "podano liczbę jednostek dawkowania i wielkość dawki"
            explanation = f"W danych testowych {representation}. Ta reguła nie ustanawia osobnego pola wymagającego dopisania nazwy substancji bezpośrednio obok ilości. Nie oznacza to sprawdzenia pozostałych wymogów recepty."
        results.append(_result(
            "RPSY-006-001", "Sposób podania ilości — § 6 ust. 1", status, explanation,
            "Rozporządzenie Ministra Zdrowia z 11.09.2006 r., tekst jednolity Dz.U. 2025 poz. 1678, § 6 ust. 1.",
        ))

    # § 6 ust. 2 — one controlled/psychotropic preparation and no other medicines.
    if scope == "no":
        status = STATUS_NA
        explanation = "Użytkownik oznaczył preparat jako pozostający poza zakresem tej regulacji; klasyfikacja nie została przez RxGuard zweryfikowana."
    elif scope != "yes":
        status = STATUS_REVIEW
        explanation = "Nie potwierdzono zakresu prawnego preparatu, dlatego tej reguły nie można rozstrzygnąć."
    elif special_count == 1 and other_count == 0:
        status = STATUS_PRELIMINARY
        explanation = "W danych testowych wskazano jeden preparat zawierający środek odurzający lub substancję psychotropową i zero innych produktów leczniczych."
    else:
        status = STATUS_POTENTIAL
        explanation = "Dane testowe wskazują inną liczbę preparatów objętych regulacją lub obecność innych produktów leczniczych na tej samej recepcie. Wymaga to weryfikacji względem oryginalnej recepty."
    results.append(_result(
        "RPSY-006-002", "Jeden preparat objęty regulacją — § 6 ust. 2", status, explanation,
        "Rozporządzenie Ministra Zdrowia z 11.09.2006 r., tekst jednolity Dz.U. 2025 poz. 1678, § 6 ust. 2.",
    ))

    # § 7 ust. 3 applies to the prescriptions described in § 7 ust. 1 (I-N and II-P).
    if scope == "no" and group in CONTROLLED_GROUPS_FOR_90_DAY_RULE:
        status = STATUS_REVIEW
        explanation = "Dane są sprzeczne: zakres oznaczono jako nieobjęty regulacją, ale wskazano grupę I-N lub II-P. Wymaga korekty klasyfikacji."
    elif scope == "no":
        status = STATUS_NA
        explanation = "Użytkownik oznaczył preparat jako pozostający poza zakresem rozporządzenia; reguła dotycząca grup I-N i II-P nie jest stosowana."
    elif scope == "unknown" and group in CONTROLLED_GROUPS_FOR_90_DAY_RULE:
        status = STATUS_REVIEW
        explanation = "Wskazano grupę I-N lub II-P, ale nie potwierdzono zakresu produktu. Zweryfikuj klasyfikację przed interpretacją."
    elif group not in CONTROLLED_GROUPS_FOR_90_DAY_RULE:
        status = STATUS_REVIEW if group == "unknown" else STATUS_NA
        explanation = (
            "Nie ustalono grupy substancji; potrzebna jest weryfikacja klasyfikacji."
            if group == "unknown" else
            "W tej wersji reguła § 7 ust. 3 jest ograniczona do grup I-N i II-P wskazanych w § 7 ust. 1."
        )
    elif dosage_present is True:
        status = STATUS_PRELIMINARY
        explanation = "W danych testowych potwierdzono obecność sposobu dawkowania. RxGuard nie ocenia jego klinicznej poprawności ani jednoznaczności."
    elif dosage_present is False:
        status = STATUS_POTENTIAL
        explanation = "W danych testowych nie potwierdzono sposobu dawkowania wymaganego przez § 7 ust. 3 dla wskazanej grupy."
    else:
        status = STATUS_REVIEW
        explanation = "Nie określono, czy sposób dawkowania jest podany."
    results.append(_result(
        "RPSY-007-003", "Sposób dawkowania dla grup I-N / II-P — § 7 ust. 3", status, explanation,
        "Rozporządzenie Ministra Zdrowia z 11.09.2006 r., tekst jednolity Dz.U. 2025 poz. 1678, § 7 ust. 1 i 3.",
    ))

    # § 7 ust. 1 — maximum 90 days for group I-N and II-P. Days are manually provided.
    if scope == "no" and group in CONTROLLED_GROUPS_FOR_90_DAY_RULE:
        status = STATUS_REVIEW
        explanation = "Dane są sprzeczne: zakres oznaczono jako nieobjęty regulacją, ale wskazano grupę I-N lub II-P. Wymaga korekty klasyfikacji."
    elif scope == "no":
        status = STATUS_NA
        explanation = "Użytkownik oznaczył preparat jako pozostający poza zakresem rozporządzenia; limit 90 dni nie jest oceniany."
    elif scope == "unknown" and group in CONTROLLED_GROUPS_FOR_90_DAY_RULE:
        status = STATUS_REVIEW
        explanation = "Wskazano grupę I-N lub II-P, ale nie potwierdzono zakresu produktu. Zweryfikuj klasyfikację przed interpretacją."
    elif group not in CONTROLLED_GROUPS_FOR_90_DAY_RULE:
        status = STATUS_REVIEW if group == "unknown" else STATUS_NA
        explanation = (
            "Nie ustalono grupy substancji; potrzebna jest weryfikacja klasyfikacji."
            if group == "unknown" else
            "Limit 90 dni z § 7 ust. 1 dotyczy w tej regule grup I-N i II-P."
        )
    elif estimated_days is None:
        status = STATUS_REVIEW
        explanation = "Nie podano oszacowanego okresu stosowania. RxGuard nie wylicza go z dowolnego tekstu dawkowania; musi go zweryfikować uprawniony użytkownik."
    elif int(estimated_days) < 1:
        status = STATUS_POTENTIAL
        explanation = "Podany okres stosowania jest nieprawidłowy (musi być dodatnią liczbą dni)."
    elif int(estimated_days) > 90:
        status = STATUS_POTENTIAL
        explanation = "Wprowadzony okres stosowania przekracza 90 dni. Wymaga to pilnej weryfikacji przez farmaceutę względem właściwych danych recepty i pacjenta."
    else:
        status = STATUS_PRELIMINARY
        explanation = f"Wprowadzony przez użytkownika okres wynosi {int(estimated_days)} dni, czyli nie przekracza 90 dni. RxGuard nie wyliczył tej wartości i nie ocenił zapotrzebowania pacjenta."
    results.append(_result(
        "RPSY-007-001", "Maksymalny okres 90 dni — § 7 ust. 1", status, explanation,
        "Rozporządzenie Ministra Zdrowia z 11.09.2006 r., tekst jednolity Dz.U. 2025 poz. 1678, § 7 ust. 1.",
    ))

    return results


def status_label(status: str) -> str:
    return {
        STATUS_PRELIMINARY: "Wstępnie spełnione",
        STATUS_POTENTIAL: "Potencjalna niezgodność",
        STATUS_REVIEW: "Wymaga weryfikacji",
        STATUS_NA: "Poza zakresem",
    }.get(status, "Nieznany status")
