"""Cobro: efectivo con cambio, tarjeta, transferencia, mixto, propina y fiado."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from lonchi.core.errors import CashClosedError, NotFoundError, ValidationError
from lonchi.core.models import PaymentLine
from lonchi.core.sales_math import change_for, validate_payment_split
from lonchi.data.repos import CashRepo, CreditRepo, CustomerRepo, OrderRepo, PaymentRepo
from lonchi.services.inventory import InventoryService


@dataclass
class PaidOrder:
    order_id: int
    subtotal_cents: int
    tip_cents: int
    total_cents: int
    change_cents: int
    methods: list[str] = field(default_factory=list)
    credit_cents: int = 0
    customer_id: int | None = None


class PaymentService:
    def __init__(self, db):
        self.db = db
        self.orders = OrderRepo(db)
        self.payments = PaymentRepo(db)
        self.cash = CashRepo(db)
        self.customers = CustomerRepo(db)
        self.credit = CreditRepo(db)
        self.inventory = InventoryService(db)
        self.log = logging.getLogger("lonchi.payments")

    def quote(self, order_id: int, tip_cents: int = 0) -> dict:
        subtotal = self.orders.subtotal(order_id)
        return {"subtotal_cents": subtotal, "tip_cents": tip_cents, "total_cents": subtotal + tip_cents}

    def pay_order(
        self,
        order_id: int,
        payments: list[PaymentLine],
        tip_cents: int = 0,
        cash_received_cents: int | None = None,
        customer_id: int | None = None,
        staff_id: int | None = None,
    ) -> PaidOrder:
        try:
            order = self.orders.get(order_id)
        except KeyError as exc:
            raise NotFoundError("Esa cuenta ya no existe. Actualiza la pantalla.") from exc
        if order["status"] != "abierta":
            raise ValidationError("Esta cuenta ya se cobró o se canceló.")
        if not self.orders.items(order_id):
            raise ValidationError("La cuenta no tiene platillos. Agrega uno antes de cobrar.")
        if tip_cents < 0:
            raise ValidationError("La propina no puede ser negativa.")

        subtotal = self.orders.subtotal(order_id)
        total = subtotal + tip_cents
        entries = [entry for entry in payments if entry.amount_cents > 0]
        if not entries:
            raise ValidationError("Elige cómo va a pagar el cliente.")
        validate_payment_split(total, [entry.amount_cents for entry in entries])

        cash_entries = [entry for entry in entries if entry.method == "efectivo"]
        if len(cash_entries) > 1:
            raise ValidationError("Solo puede haber un pago en efectivo por cuenta.")
        cash_amount = cash_entries[0].amount_cents if cash_entries else 0
        session = self.cash.current()
        if cash_amount > 0 and session is None:
            raise CashClosedError("La caja está cerrada. Ábrela antes de cobrar en efectivo.")

        received = cash_amount if cash_received_cents is None else int(cash_received_cents)
        if cash_amount == 0 and received:
            raise ValidationError("Solo el efectivo lleva cambio.")
        change = change_for(received, cash_amount) if cash_amount else 0

        fiado_entries = [entry for entry in entries if entry.method == "fiado"]
        fiado_amount = sum(entry.amount_cents for entry in fiado_entries)
        if fiado_entries:
            if not customer_id:
                raise ValidationError("Para fiar, elige al cliente de la lista.")
            try:
                self.customers.get(customer_id)
            except KeyError as exc:
                raise ValidationError("Elige un cliente que ya esté registrado.") from exc

        # The tip is kept with the cash part when the customer pays cash.
        cash_tip = tip_cents if cash_amount > 0 else 0

        session_id = int(session["id"]) if session else None
        method_names: list[str] = []
        with self.db.tx():
            for entry in entries:
                if entry.method not in method_names:
                    method_names.append(entry.method)
                self.payments.add(
                    order_id=order_id,
                    method=entry.method,
                    amount_cents=entry.amount_cents,
                    tip_cents=cash_tip if entry.method == "efectivo" else 0,
                    received_cents=received if entry.method == "efectivo" else None,
                    change_cents=change if entry.method == "efectivo" else 0,
                    reference=entry.reference,
                    customer_id=customer_id if entry.method == "fiado" else None,
                    cash_session_id=session_id,
                )
            if fiado_amount:
                self.credit.add_entry(customer_id, "cargo", fiado_amount, f"Cuenta #{order_id}", order_id)
                self._recalculate_balance(customer_id)
            self.orders.set_tip(order_id, tip_cents)
            self.orders.close(order_id, "cobrada", session_id)
            self.inventory.deduct_for_order(order_id)

        self.log.info(
            "Cuenta %s cobrada total=%s metodos=%s propina=%s cambio=%s",
            order_id,
            total,
            method_names,
            tip_cents,
            change,
        )
        return PaidOrder(
            order_id=order_id,
            subtotal_cents=subtotal,
            tip_cents=tip_cents,
            total_cents=total,
            change_cents=change,
            methods=method_names,
            credit_cents=fiado_amount,
            customer_id=customer_id,
        )

    def pay_with_cash(self, order_id: int, received_cents: int, tip_cents: int = 0, staff_id: int | None = None) -> PaidOrder:
        total = self.orders.subtotal(order_id) + tip_cents
        return self.pay_order(
            order_id,
            [PaymentLine("efectivo", total)],
            tip_cents=tip_cents,
            cash_received_cents=received_cents,
            staff_id=staff_id,
        )

    def _recalculate_balance(self, customer_id: int) -> None:
        charges = self.credit.charges_total(customer_id)
        payments = self.credit.payments_total(customer_id)
        self.customers.set_balance(customer_id, charges - payments)
