from decimal import Decimal

import pytest

from rxguard.engine import check_declared_quantity


def test_quantity_matches():
    result = check_declared_quantity(20, 30, 600)
    assert result.matches is True
    assert result.calculated_total_mg == Decimal("600")


def test_quantity_mismatch():
    result = check_declared_quantity(20, 30, 500)
    assert result.matches is False
    assert result.calculated_total_mg == Decimal("600")


def test_fractional_number_of_units_is_rejected():
    with pytest.raises(ValueError):
        check_declared_quantity(20, 2.5, 50)
