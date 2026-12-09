"""Fiado: clientes, cargos, abonos, saldos e historial."""

from __future__ import annotations

import logging

from lonchi.core.errors import NotFoundError, ValidationError
from lonchi.data.repos import CreditRepo, CustomerRepo


class CreditService:
    def __init__(self, db):
        self.db = db
        self.customers = CustomerRepo(db)
        self.credit = CreditRepo(db)
        self.log = logging.getLogger("lonchi.credit")

    def list_customers(self, search: str = "") -> list[dict]:
        return [dict(row) for row in self.customers.list(search)]

    def get(self, customer_id: int) -> dict:
        try:
            return dict(self.customers.get(customer_id))
        except KeyError as exc:
            raise NotFoundError("Ese cliente no existe. Actualiza la pantalla.") from exc

    def create_customer(self, name: str, phone: str = "", notes: str = "") -> int:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Escribe el nombre del cliente.")
        if self.customers.find_by_name(name):
            raise ValidationError("Ya hay un cliente con ese nombre. Búscalo en la lista.")
        customer_id = self.customers.create(name, phone.strip(), notes.strip())
        self.log.info("Cliente creado id=%s", customer_id)
        return customer_id

    def find_or_create(self, name: str, phone: str = "") -> int:
        existing = self.customers.find_by_name((name or "").strip())
        if existing:
            return int(existing["id"])
        return self.create_customer(name, phone)

    def add_charge(self, customer_id: int, amount_cents: int, note: str = "", order_id: int | None = None) -> int:
        if amount_cents <= 0:
            raise ValidationError("El cargo debe ser mayor que cero.")
        self.get(customer_id)
        with self.db.tx():
            entry_id = self.credit.add_entry(customer_id, "cargo", amount_cents, note.strip(), order_id)
            self._recalculate(customer_id)
        self.log.info("Fiado cargo cliente=%s importe=%s", customer_id, amount_cents)
        return entry_id

    def add_payment(self, customer_id: int, amount_cents: int, note: str = "") -> int:
        if amount_cents <= 0:
            raise ValidationError("El abono debe ser mayor que cero.")
        customer = self.get(customer_id)
        if amount_cents > int(customer["balance_cents"]):
            raise ValidationError(
                f"El abono es mayor que lo que debe (${customer['balance_cents'] / 100:,.2f}). Revisa el importe."
            )
        with self.db.tx():
            entry_id = self.credit.add_entry(customer_id, "abono", amount_cents, note.strip())
            self._recalculate(customer_id)
        self.log.info("Fiado abono cliente=%s importe=%s", customer_id, amount_cents)
        return entry_id

    def history(self, customer_id: int, limit: int = 100) -> list[dict]:
        self.get(customer_id)
        return [dict(row) for row in self.credit.entries(customer_id, limit)]

    def debtors(self) -> list[dict]:
        return [row for row in self.list_customers() if int(row["balance_cents"]) > 0]

    def total_debt(self) -> int:
        return sum(int(row["balance_cents"]) for row in self.customers.list())

    def update_customer(self, customer_id: int, name: str | None = None, phone: str | None = None, notes: str | None = None) -> None:
        self.get(customer_id)
        if name is not None and not name.strip():
            raise ValidationError("El nombre del cliente no puede quedar vacío.")
        self.customers.update(customer_id, name.strip() if name else None, phone, notes)

    def _recalculate(self, customer_id: int) -> None:
        charges = self.credit.charges_total(customer_id)
        payments = self.credit.payments_total(customer_id)
        self.customers.set_balance(customer_id, charges - payments)
