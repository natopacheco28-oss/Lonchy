import pytest

from lonchi.core.errors import ValidationError


def test_open_and_close_with_exact_count(ctx, order_with_tacos, open_cash):
    ctx.payments.pay_with_cash(order_with_tacos, 3600)
    bias = ctx.cash.breakdown(open_cash)
    assert bias["expected_cents"] == 53600
    cut = ctx.cash.close_session(53600)
    assert cut.difference_cents == 0
    assert cut.tickets == 1
    assert ctx.cash.current_session() is None


def test_cut_difference_is_reported(ctx, order_with_tacos, open_cash):
    ctx.payments.pay_with_cash(order_with_tacos, 3600)
    cut = ctx.cash.close_session(53000)
    assert cut.difference_cents == -600
    assert ctx.cash.history()[0]["difference_cents"] == -600


def test_entries_and_withdrawals_change_expected(ctx, open_cash):
    ctx.cash.add_movement("entrada", 10000, "Cambio de billete")
    ctx.cash.add_movement("salida", 5000, "Compra de tortillas")
    breakdown = ctx.cash.breakdown(open_cash)
    assert breakdown["entries_cents"] == 10000
    assert breakdown["withdrawals_cents"] == 5000
    assert breakdown["expected_cents"] == 55000


def test_movement_needs_reason_and_amount(ctx, open_cash):
    with pytest.raises(ValidationError):
        ctx.cash.add_movement("salida", 0, "Algo")
    with pytest.raises(ValidationError):
        ctx.cash.add_movement("salida", 100, "  ")


def test_cannot_open_twice(ctx, open_cash):
    with pytest.raises(ValidationError):
        ctx.cash.open_session(10000)


def test_cannot_close_without_session(ctx):
    with pytest.raises(ValidationError):
        ctx.cash.close_session(0)


def test_cut_ignores_card_money(ctx, product_id, open_cash):
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id, 2)
    from lonchi.core.models import PaymentLine

    ctx.payments.pay_order(order_id, [PaymentLine("tarjeta", 3600)])
    breakdown = ctx.cash.breakdown(open_cash)
    assert breakdown["cash_sales_cents"] == 0
    assert breakdown["expected_cents"] == 50000
    assert breakdown["by_method"][0]["method"] == "tarjeta"


def test_persistent_cut_history(ctx, open_cash):
    ctx.cash.close_session(50000, note="Sin ventas")
    history = ctx.cash.history()
    assert len(history) == 1
    assert history[0]["note"] == "Sin ventas"
    assert history[0]["closed_at"]
