"""Reglas puras de dinero: totales, cambio, propina y división de cuentas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .errors import MoneyError, ValidationError


def line_total(unit_price_cents: int, qty: int) -> int:
    if qty < 0:
        raise ValidationError("La cantidad no puede ser negativa.")
    return int(unit_price_cents) * int(qty)


def cart_total(lines: Iterable[tuple[int, int]]) -> int:
    """Sum (unit_price_cents, qty) pairs."""
    return sum(line_total(price, qty) for price, qty in lines)


def order_total(subtotal_cents: int, tip_cents: int = 0) -> int:
    if subtotal_cents < 0 or tip_cents < 0:
        raise MoneyError("Los importes no pueden ser negativos.")
    return int(subtotal_cents) + int(tip_cents)


def change_for(received_cents: int, due_cents: int) -> int:
    """Cash change. Raise MoneyError when the customer did not pay enough."""
    if received_cents < 0 or due_cents < 0:
        raise MoneyError("Los importes no pueden ser negativos.")
    if received_cents < due_cents:
        missing = due_cents - received_cents
        raise MoneyError(f"Faltan ${missing / 100:,.2f}. Revisa cuánto recibiste.")
    return received_cents - due_cents


def split_evenly(total_cents: int, parts: int) -> list[int]:
    """Divide an amount in equal parts without losing cents.

    $100.00 in 3 parts -> 3334, 3333, 3333.
    """
    if parts <= 0:
        raise ValidationError("El número de partes debe ser mayor que cero.")
    if total_cents < 0:
        raise MoneyError("El total no puede ser negativo.")
    base, rest = divmod(int(total_cents), parts)
    return [base + 1 if index < rest else base for index in range(parts)]


@dataclass(frozen=True)
class CutSummary:
    opening_cents: int
    cash_sales_cents: int
    cash_tips_cents: int
    entries_cents: int
    withdrawals_cents: int

    @property
    def expected_cents(self) -> int:
        return (
            self.opening_cents
            + self.cash_sales_cents
            + self.cash_tips_cents
            + self.entries_cents
            - self.withdrawals_cents
        )

    def difference(self, counted_cents: int) -> int:
        return int(counted_cents) - self.expected_cents


def sum_payments(payments: Iterable[int]) -> int:
    return sum(int(value) for value in payments)


def validate_payment_split(total_cents: int, parts: Sequence[int]) -> None:
    """A sale is complete only when the payments add up to the total."""
    total_paid = sum_payments(parts)
    if total_paid < total_cents:
        raise MoneyError(f"Faltan ${(total_cents - total_paid) / 100:,.2f} para completar la cuenta.")
    if total_paid > total_cents:
        raise MoneyError(f"Sobran ${(total_paid - total_cents) / 100:,.2f}. Revisa los importes.")
