import pytest

from lonchi.core.errors import MoneyError, ValidationError
from lonchi.core.money import fmt, parse_money, percent_of, to_cents, to_pesos
from lonchi.core.sales_math import (
    CutSummary,
    cart_total,
    change_for,
    line_total,
    order_total,
    split_evenly,
    validate_payment_split,
)


def test_line_and_cart_total():
    assert line_total(1800, 2) == 3600
    assert cart_total([(1800, 2), (3500, 1)]) == 7100


def test_order_total_with_tip():
    assert order_total(7100, 500) == 7600
    assert order_total(7100) == 7100


def test_change_is_exact():
    assert change_for(10000, 8500) == 1500
    assert change_for(8500, 8500) == 0


def test_change_when_not_enough_money():
    with pytest.raises(MoneyError) as error:
        change_for(8000, 8500)
    assert "Faltan" in str(error.value)


def test_cut_expected_with_movements_and_tips():
    cut = CutSummary(opening_cents=50000, cash_sales_cents=120000, cash_tips_cents=5000, entries_cents=10000, withdrawals_cents=20000)
    assert cut.expected_cents == 165000
    assert cut.difference(164000) == -1000
    assert cut.difference(166000) == 1000


def test_split_evenly_keeps_every_cent():
    parts = split_evenly(10000, 3)
    assert parts == [3334, 3333, 3333]
    assert sum(parts) == 10000


def test_split_evenly_rejects_bad_parts():
    with pytest.raises(ValidationError):
        split_evenly(1000, 0)


def test_payment_split_validation():
    validate_payment_split(10000, [6000, 4000])
    with pytest.raises(MoneyError):
        validate_payment_split(10000, [6000])
    with pytest.raises(MoneyError):
        validate_payment_split(10000, [6000, 4500])


def test_money_helpers():
    assert to_cents("85.50") == 8550
    assert to_cents(85) == 8500
    assert str(to_pesos(8550)) == "85.50"
    assert fmt(123450) == "$1,234.50"
    assert fmt(-1200) == "-$12.00"
    assert parse_money("$1,234.50") == 123450
    assert percent_of(10000, 10) == 1000


def test_parse_money_rejects_bad_text():
    with pytest.raises(ValidationError):
        parse_money("diez")
    with pytest.raises(ValidationError):
        parse_money("")
    with pytest.raises(ValidationError):
        parse_money("1.2.3")
