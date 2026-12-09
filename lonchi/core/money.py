"""Dinero en centavos. Nunca se guardan pesos con decimales flotantes."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from .errors import ValidationError

CENT = Decimal("0.01")


def to_cents(value: object) -> int:
    """Convert pesos (int, float, Decimal or text) to integer cents."""
    if isinstance(value, int):
        return value * 100
    try:
        amount = Decimal(str(value))
    except Exception as exc:  # noqa: BLE001 - convert to a friendly error
        raise ValidationError("Escribe un número válido, por ejemplo 85.50.") from exc
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def to_pesos(cents: int) -> Decimal:
    """Convert integer cents to a Decimal amount of pesos."""
    return (Decimal(cents) / 100).quantize(CENT, rounding=ROUND_HALF_UP)


def fmt(cents: int) -> str:
    """Format cents as Mexican pesos: $1,234.50 (negative: -$12.00)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


def parse_money(text: str) -> int:
    """Read an amount typed by the user and return cents.

    Accepts: "85", "85.5", "$1,234.50", " 30 ". Raises ValidationError.
    """
    raw = (text or "").strip().replace("$", "").replace(" ", "").replace(",", "")
    if not raw:
        raise ValidationError("Escribe un importe.")
    if raw.count(".") > 1:
        raise ValidationError("Escribe un importe válido, por ejemplo 85.50.")
    try:
        amount = Decimal(raw)
    except Exception as exc:  # noqa: BLE001
        raise ValidationError("Escribe un importe válido, por ejemplo 85.50.") from exc
    if amount < 0:
        raise ValidationError("El importe no puede ser negativo.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def percent_of(cents: int, percent: int) -> int:
    """Return a percentage of an amount in cents, rounded to the nearest cent."""
    if percent < 0:
        raise ValidationError("El porcentaje no puede ser negativo.")
    return int((Decimal(cents) * Decimal(percent) / Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
