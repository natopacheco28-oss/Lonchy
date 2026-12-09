import pytest

from lonchi.core.errors import ValidationError


def test_charge_and_abono_keep_balance(ctx):
    customer_id = ctx.credit.create_customer("Don Beto")
    ctx.credit.add_charge(customer_id, 15000, "Comida del lunes")
    ctx.credit.add_payment(customer_id, 5000, "Abono en efectivo")
    assert ctx.credit.get(customer_id)["balance_cents"] == 10000
    history = ctx.credit.history(customer_id)
    assert [entry["kind"] for entry in history] == ["abono", "cargo"]


def test_abono_cannot_exceed_debt(ctx):
    customer_id = ctx.credit.create_customer("Doña Luz")
    ctx.credit.add_charge(customer_id, 5000)
    with pytest.raises(ValidationError):
        ctx.credit.add_payment(customer_id, 6000)
    assert ctx.credit.get(customer_id)["balance_cents"] == 5000


def test_no_duplicate_customer(ctx):
    ctx.credit.create_customer("Cliente Uno")
    with pytest.raises(ValidationError):
        ctx.credit.create_customer("Cliente Uno")


def test_debtors_and_total(ctx):
    first = ctx.credit.create_customer("Cliente A")
    second = ctx.credit.create_customer("Cliente B")
    third = ctx.credit.create_customer("Cliente C")
    ctx.credit.add_charge(first, 8000)
    ctx.credit.add_charge(second, 2000)
    ctx.credit.add_charge(third, 3000)
    ctx.credit.add_payment(third, 3000)
    debtors = ctx.credit.debtors()
    assert {row["name"] for row in debtors} == {"Cliente A", "Cliente B"}
    assert ctx.credit.total_debt() == 10000


def test_full_payment_clears_balance(ctx):
    customer_id = ctx.credit.create_customer("Cliente Puntual")
    ctx.credit.add_charge(customer_id, 4500)
    ctx.credit.add_payment(customer_id, 4500)
    assert ctx.credit.get(customer_id)["balance_cents"] == 0
    assert ctx.credit.debtors() == []


def test_find_or_create(ctx):
    first = ctx.credit.find_or_create("Cliente Nuevo", "555-0000")
    second = ctx.credit.find_or_create("cliente nuevo")
    assert first == second
