"""Gastos del negocio."""

from __future__ import annotations

import logging

from lonchi.core.errors import NotFoundError, ValidationError
from lonchi.data.repos import ExpenseRepo


class ExpenseService:
    def __init__(self, db):
        self.db = db
        self.expenses = ExpenseRepo(db)
        self.log = logging.getLogger("lonchi.expenses")

    def add(self, description: str, amount_cents: int, category: str = "General", staff_id: int | None = None) -> int:
        if not (description or "").strip():
            raise ValidationError("Escribe qué se compró o pagó.")
        if amount_cents <= 0:
            raise ValidationError("El gasto debe ser mayor que cero.")
        expense_id = self.expenses.add(description.strip(), amount_cents, (category or "General").strip(), None, staff_id)
        self.log.info("Gasto %s importe=%s", description.strip(), amount_cents)
        return expense_id

    def list(self, start: str | None = None, end: str | None = None) -> list[dict]:
        return [dict(row) for row in self.expenses.list(start, end)]

    def total(self, start: str, end: str) -> int:
        return self.expenses.total(start, end)

    def delete(self, expense_id: int) -> None:
        try:
            self.expenses.delete(expense_id)
        except Exception as exc:  # noqa: BLE001
            raise NotFoundError("No se pudo borrar ese gasto.") from exc
