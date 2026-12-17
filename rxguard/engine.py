"""Deterministyczne reguły demonstracyjne RxGuard.

Ten moduł nie zawiera reguł prawnych ani medycznych.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class QuantityCheckResult:
    strength_per_unit_mg: Decimal
    units_per_pack: Decimal
    declared_total_mg: Decimal
    calculated_total_mg: Decimal
    matches: bool


def _to_decimal(value: Decimal | int | float | str, field_name: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} musi być liczbą.") from exc

    if not number.is_finite():
        raise ValueError(f"{field_name} musi być skończoną liczbą.")
    if number <= 0:
        raise ValueError(f"{field_name} musi być większe od zera.")
    return number


def check_declared_quantity(
    strength_per_unit_mg: Decimal | int | float | str,
    units_per_pack: Decimal | int | float | str,
    declared_total_mg: Decimal | int | float | str,
) -> QuantityCheckResult:
    """Compare declared total with strength per unit multiplied by pack units.

    Caller must ensure both mass values describe the same substance and basis.
    This is arithmetic only; it does not establish legal or clinical correctness.
    """
    strength = _to_decimal(strength_per_unit_mg, "Ilość na jednostkę")
    units = _to_decimal(units_per_pack, "Liczba jednostek")
    if units != units.to_integral_value():
        raise ValueError("Liczba jednostek musi być liczbą całkowitą.")
    declared = _to_decimal(declared_total_mg, "Zadeklarowana ilość")

    calculated = strength * units

    return QuantityCheckResult(
        strength_per_unit_mg=strength,
        units_per_pack=units,
        declared_total_mg=declared,
        calculated_total_mg=calculated,
        matches=(calculated == declared),
    )
