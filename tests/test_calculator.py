"""Kalkulator harus menghitung dengan benar, dan menolak apa pun selain hitungan biasa."""

import pytest

from src.calculator import CalculationError, calculate, format_number


@pytest.mark.parametrize("expression, expected", [
    ("0.02 * 30000000", "600000"),
    ("min(4% * 2000000, 75000)", "75000"),
    ("(1/3) * 3", "1"),
    ("0.1 + 0.2", "0.3"),
    ("round(10/3, 2)", "3.33"),
    ("-5 + 10", "5"),
])
def test_calculates(expression, expected):
    assert format_number(calculate(expression)) == expected


@pytest.mark.parametrize("expression", [
    "8.000 * 2",            # titik ribuan, bisa terbaca sebagai 8
    "1,5 * 2",              # koma desimal
    "2 ** 99",
    "__import__('os')",
    "open('x')",
    "'a' * 3",
    "a + 1",
    "1 / 0",
    "",
    "9" * 300,
])
def test_rejects_unclear_or_dangerous_input(expression):
    with pytest.raises(CalculationError):
        calculate(expression)
