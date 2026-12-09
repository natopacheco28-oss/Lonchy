"""Caja: apertura, entradas, salidas y corte con diferencia."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from lonchi.core.errors import NotFoundError, ValidationError
from lonchi.core.sales_math import CutSummary
from lonchi.data.repos import CashRepo, PaymentRepo


@dataclass
class CutResult:
    session_id: int
    opening_cents: int
    cash_sales_cents: int
    cash_tips_cents: int
    entries_cents: int
    withdrawals_cents: int
    expected_cents: int
    counted_cents: int
    difference_cents: int
    tickets: int = 0
    by_method: list[dict] = field(default_factory=list)


class CashService:
    def __init__(self, db):
        self.db = db
        self.cash = CashRepo(db)
        self.payments = PaymentRepo(db)
        self.log = logging.getLogger("lonchi.cash")

    def current_session(self) -> dict | None:
        row = self.cash.current()
        return dict(row) if row else None

    def require_session(self) -> dict:
        session = self.current_session()
        if session is None:
            raise ValidationError("La caja está cerrada. Ábrela primero.")
        return session

    def open_session(self, opening_cents: int, staff_id: int | None = None) -> int:
        if opening_cents < 0:
            raise ValidationError("El fondo de caja no puede ser negativo.")
        if self.cash.current() is not None:
            raise ValidationError("Ya hay una caja abierta. Haz el corte antes de abrir otra.")
        session_id = self.cash.open(opening_cents, staff_id)
        self.log.info("Caja abierta id=%s fondo=%s", session_id, opening_cents)
        return session_id

    def add_movement(self, kind: str, amount_cents: int, reason: str) -> int:
        if kind not in {"entrada", "salida"}:
            raise ValidationError("Elige si es entrada o salida de dinero.")
        if amount_cents <= 0:
            raise ValidationError("Escribe un importe mayor que cero.")
        if not (reason or "").strip():
            raise ValidationError("Escribe para qué fue el movimiento.")
        session = self.require_session()
        movement_id = self.cash.add_movement(int(session["id"]), kind, amount_cents, reason.strip())
        self.log.info("Caja movimiento %s %s %s", kind, amount_cents, reason)
        return movement_id

    def movements(self, session_id: int) -> list[dict]:
        return [dict(row) for row in self.cash.movements(session_id)]

    def breakdown(self, session_id: int) -> dict:
        try:
            session = self.cash.get(session_id)
        except KeyError as exc:
            raise NotFoundError("No encontramos esa caja.") from exc
        cash_sales, cash_tips = self.payments.cash_in_session(session_id)
        entries, withdrawals = self.cash.movement_totals(session_id)
        summary = CutSummary(
            opening_cents=int(session["opening_cents"]),
            cash_sales_cents=cash_sales,
            cash_tips_cents=cash_tips,
            entries_cents=entries,
            withdrawals_cents=withdrawals,
        )
        return {
            "session_id": session_id,
            "opened_at": session["opened_at"],
            "opening_cents": summary.opening_cents,
            "cash_sales_cents": summary.cash_sales_cents,
            "cash_tips_cents": summary.cash_tips_cents,
            "entries_cents": summary.entries_cents,
            "withdrawals_cents": summary.withdrawals_cents,
            "expected_cents": summary.expected_cents,
            "tickets": self.payments.session_ticket_count(session_id),
            "by_method": [dict(row) for row in self.payments.session_totals(session_id)],
        }

    def expected(self, session_id: int) -> int:
        return int(self.breakdown(session_id)["expected_cents"])

    def close_session(self, counted_cents: int, staff_id: int | None = None, note: str = "") -> CutResult:
        if counted_cents < 0:
            raise ValidationError("El efectivo contado no puede ser negativo.")
        session = self.require_session()
        session_id = int(session["id"])
        data = self.breakdown(session_id)
        expected = int(data["expected_cents"])
        difference = counted_cents - expected
        with self.db.tx():
            self.cash.close(session_id, counted_cents, expected, difference, staff_id, note.strip())
        self.log.info("Corte caja %s esperado=%s contado=%s diferencia=%s", session_id, expected, counted_cents, difference)
        return CutResult(
            session_id=session_id,
            opening_cents=int(data["opening_cents"]),
            cash_sales_cents=int(data["cash_sales_cents"]),
            cash_tips_cents=int(data["cash_tips_cents"]),
            entries_cents=int(data["entries_cents"]),
            withdrawals_cents=int(data["withdrawals_cents"]),
            expected_cents=expected,
            counted_cents=counted_cents,
            difference_cents=difference,
            tickets=int(data["tickets"]),
            by_method=data["by_method"],
        )

    def history(self, limit: int = 30) -> list[dict]:
        return [dict(row) for row in self.cash.sessions(limit)]
