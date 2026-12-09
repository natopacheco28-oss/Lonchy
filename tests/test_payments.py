import pytest

from lonchi.core.errors import CashClosedError, MoneyError, ValidationError
from lonchi.core.models import PaymentLine
from lonchi.data.repos import PaymentRepo


def test_cash_payment_with_change(ctx, order_with_tacos, open_cash):
    paid = ctx.payments.pay_with_cash(order_with_tacos, 4000)
    assert paid.total_cents == 3600
    assert paid.change_cents == 400
    assert ctx.orders.get(order_with_tacos)["status"] == "cobrada"
    payments = PaymentRepo(ctx.db).for_order(order_with_tacos)
    assert payments[0]["received_cents"] == 4000
    assert payments[0]["change_cents"] == 400
    assert payments[0]["cash_session_id"] == open_cash


def test_cash_payment_requires_open_session(ctx, order_with_tacos):
    with pytest.raises(CashClosedError):
        ctx.payments.pay_with_cash(order_with_tacos, 4000)
    assert ctx.orders.get(order_with_tacos)["status"] == "abierta"


def test_not_enough_cash(ctx, order_with_tacos, open_cash):
    with pytest.raises(MoneyError):
        ctx.payments.pay_with_cash(order_with_tacos, 3000)
    assert ctx.orders.get(order_with_tacos)["status"] == "abierta"


def test_tip_goes_to_cash_cut(ctx, order_with_tacos, open_cash):
    ctx.payments.pay_with_cash(order_with_tacos, 5000, tip_cents=500)
    breakdown = ctx.cash.breakdown(open_cash)
    assert breakdown["cash_sales_cents"] == 3600
    assert breakdown["cash_tips_cents"] == 500
    assert breakdown["expected_cents"] == 50000 + 3600 + 500
    assert ctx.orders.get(order_with_tacos)["tip_cents"] == 500


def test_card_payment_without_cash_session(ctx, order_with_tacos):
    paid = ctx.payments.pay_order(order_with_tacos, [PaymentLine("tarjeta", 3600)])
    assert paid.change_cents == 0
    assert ctx.orders.get(order_with_tacos)["status"] == "cobrada"


def test_mixed_payment_cash_and_card(ctx, order_with_tacos, open_cash):
    paid = ctx.payments.pay_order(
        order_with_tacos,
        [PaymentLine("efectivo", 2000), PaymentLine("tarjeta", 1600)],
        cash_received_cents=2000,
    )
    assert paid.change_cents == 0
    methods = {payment["method"]: payment["amount_cents"] for payment in PaymentRepo(ctx.db).for_order(order_with_tacos)}
    assert methods == {"efectivo": 2000, "tarjeta": 1600}


def test_mixed_payment_does_not_match_total(ctx, order_with_tacos, open_cash):
    with pytest.raises(MoneyError):
        ctx.payments.pay_order(
            order_with_tacos,
            [PaymentLine("efectivo", 1000), PaymentLine("tarjeta", 1000)],
            cash_received_cents=1000,
        )


def test_fiado_creates_balance_and_history(ctx, order_with_tacos):
    customer_id = ctx.credit.create_customer("Doña Mari", "555-1234567")
    ctx.payments.pay_order(order_with_tacos, [PaymentLine("fiado", 3600)], customer_id=customer_id)
    customer = ctx.credit.get(customer_id)
    assert customer["balance_cents"] == 3600
    history = ctx.credit.history(customer_id)
    assert history[0]["kind"] == "cargo"
    assert history[0]["order_id"] == order_with_tacos


def test_fiado_requires_customer(ctx, order_with_tacos):
    with pytest.raises(ValidationError):
        ctx.payments.pay_order(order_with_tacos, [PaymentLine("fiado", 3600)])
    assert PaymentRepo(ctx.db).for_order(order_with_tacos) == []
    assert ctx.orders.get(order_with_tacos)["status"] == "abierta"


def test_cannot_pay_twice(ctx, order_with_tacos, open_cash):
    ctx.payments.pay_with_cash(order_with_tacos, 3600)
    with pytest.raises(ValidationError):
        ctx.payments.pay_with_cash(order_with_tacos, 3600)


def test_empty_order_cannot_be_paid(ctx, open_cash):
    order_id = ctx.orders.start_order(kind="mostrador")
    with pytest.raises(ValidationError):
        ctx.payments.pay_with_cash(order_id, 1000)


def test_unknown_method_is_rejected():
    with pytest.raises(ValueError):
        PaymentLine("bitcoin", 1000)
