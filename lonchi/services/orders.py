"""Cuentas, mesas, comandas y división de cuentas."""

from __future__ import annotations

import logging
from typing import Iterable

from lonchi.core.errors import NotFoundError, ValidationError
from lonchi.core.models import ORDER_KINDS, today_iso
from lonchi.data.repos import OrderRepo, ProductRepo, TableRepo


class OrderService:
    def __init__(self, db):
        self.db = db
        self.orders = OrderRepo(db)
        self.products = ProductRepo(db)
        self.tables = TableRepo(db)
        self.log = logging.getLogger("lonchi.orders")

    # --- Cuentas ----------------------------------------------------------

    def start_order(
        self,
        kind: str = "mostrador",
        table_id: int | None = None,
        customer_name: str | None = None,
        address: str | None = None,
        phone: str | None = None,
        staff_id: int | None = None,
    ) -> int:
        if kind not in ORDER_KINDS:
            raise ValidationError("Elige el tipo de pedido.")
        if kind == "mesa" and not table_id:
            raise ValidationError("Elige una mesa para abrir la cuenta.")
        if kind == "domicilio" and not (customer_name or "").strip():
            raise ValidationError("Escribe el nombre de quien pide el domicilio.")
        if table_id:
            existing = self.orders.open_order_for_table(table_id)
            if existing:
                return int(existing["id"])
        order_id = self.orders.create(
            kind=kind,
            table_id=table_id,
            customer_name=(customer_name or "").strip() or None,
            address=(address or "").strip() or None,
            phone=(phone or "").strip() or None,
            staff_id=staff_id,
        )
        self.log.info("Cuenta abierta id=%s tipo=%s mesa=%s", order_id, kind, table_id)
        return order_id

    def get(self, order_id: int) -> dict:
        try:
            return dict(self.orders.get(order_id))
        except KeyError as exc:
            raise NotFoundError("Esa cuenta ya no existe. Actualiza la pantalla.") from exc

    def items(self, order_id: int) -> list[dict]:
        return [dict(row) for row in self.orders.items(order_id)]

    def open_orders(self, kind: str | None = None) -> list[dict]:
        return [dict(row) for row in self.orders.open_orders(kind)]

    def history(self, day: str | None = None) -> list[dict]:
        """Paid orders of one day, newest first."""
        return [dict(row) for row in self.orders.paid_orders(day or today_iso())]

    def open_order_for_table(self, table_id: int) -> int | None:
        row = self.orders.open_order_for_table(table_id)
        return int(row["id"]) if row else None

    def subtotal(self, order_id: int) -> int:
        return self.orders.subtotal(order_id)

    def tip(self, order_id: int) -> int:
        return int(self.get(order_id)["tip_cents"])

    def totals(self, order_id: int) -> dict:
        subtotal = self.subtotal(order_id)
        tip = self.tip(order_id)
        return {"subtotal_cents": subtotal, "tip_cents": tip, "total_cents": subtotal + tip}

    def set_tip(self, order_id: int, tip_cents: int) -> None:
        if tip_cents < 0:
            raise ValidationError("La propina no puede ser negativa.")
        self.orders.set_tip(order_id, tip_cents)

    def note_order(self, order_id: int, note: str) -> None:
        self.orders.add_note(order_id, note.strip())

    # --- Platillos en la cuenta -------------------------------------------

    def add_product(self, order_id: int, product_id: int, qty: int = 1, notes: str = "") -> int:
        if qty <= 0:
            raise ValidationError("La cantidad debe ser 1 o más.")
        try:
            product = self.products.get(product_id)
        except KeyError as exc:
            raise NotFoundError("Ese platillo ya no existe. Actualiza la pantalla.") from exc
        if not product["active"]:
            raise ValidationError("Ese platillo está dado de baja.")
        if product["sold_out"]:
            raise ValidationError(f"Hoy se agotó «{product['name']}». Elige otro platillo.")
        price = self.price_for(product_id)
        extra_note = notes.strip()
        if product["is_package"]:
            parts = self.products.components(product_id)
            if parts:
                included = ", ".join(f"{row['qty']} {row['name']}" for row in parts)
                extra_note = (extra_note + " " + f"Incluye: {included}").strip()
        return self.orders.add_item(order_id, product_id, product["name"], qty, price, extra_note)

    def price_for(self, product_id: int) -> int:
        menu_price = self.products.daily_menu_price(product_id, today_iso())
        if menu_price is not None:
            return menu_price
        return int(self.products.get(product_id)["price_cents"])

    def add_custom_item(self, order_id: int, name: str, qty: int, unit_price_cents: int, notes: str = "") -> int:
        if not (name or "").strip():
            raise ValidationError("Escribe qué se está vendiendo.")
        if qty <= 0 or unit_price_cents < 0:
            raise ValidationError("Revisa la cantidad y el precio.")
        return self.orders.add_item(order_id, None, name.strip(), qty, unit_price_cents, notes.strip())

    def set_qty(self, item_id: int, qty: int) -> None:
        if qty <= 0:
            self.remove_item(item_id)
            return
        self.orders.update_item(item_id, qty=qty)

    def change_qty(self, item_id: int, delta: int) -> None:
        try:
            item = self.orders.get_item(item_id)
        except KeyError as exc:
            raise NotFoundError("Ese platillo ya no está en la cuenta.") from exc
        self.set_qty(item_id, int(item["qty"]) + delta)

    def set_note(self, item_id: int, note: str) -> None:
        self.orders.update_item(item_id, notes=note.strip())

    def remove_item(self, item_id: int) -> None:
        self.orders.delete_item(item_id)

    # --- Mesas ------------------------------------------------------------

    def list_tables(self) -> list[dict]:
        return [dict(row) for row in self.tables.list()]

    def create_table(self, name: str, area: str | None = None) -> int:
        if not (name or "").strip():
            raise ValidationError("Escribe el nombre de la mesa.")
        return self.tables.create(name.strip(), area)

    def move_order(self, order_id: int, table_id: int | None) -> None:
        order = self.get(order_id)
        if order["status"] != "abierta":
            raise ValidationError("Solo se pueden mover cuentas abiertas.")
        previous_table = order["table_id"]
        with self.db.tx():
            self.orders.set_table(order_id, table_id)
            if previous_table and previous_table != table_id:
                self.tables.set_status(int(previous_table), "libre")
            if table_id:
                self.orders.add_note(order_id, f"Cambiada de mesa el {today_iso()}")
        self.log.info("Cuenta %s movida a mesa %s", order_id, table_id)

    def merge_orders(self, source_order_id: int, target_order_id: int) -> int:
        """Move all dishes from source into target, then cancel the source."""
        if source_order_id == target_order_id:
            raise ValidationError("Elige dos cuentas diferentes para unir.")
        source = self.get(source_order_id)
        target = self.get(target_order_id)
        if source["status"] != "abierta" or target["status"] != "abierta":
            raise ValidationError("Solo se pueden unir cuentas abiertas.")
        source_items = self.orders.items(source_order_id)
        if not source_items:
            raise ValidationError("La cuenta que quieres unir está vacía.")
        with self.db.tx():
            self.orders.move_items([int(item["id"]) for item in source_items], target_order_id)
            self.orders.close(source_order_id, "cancelada")
            self.orders.add_note(target_order_id, f"Unida de la cuenta #{source_order_id}")
        self.log.info("Cuenta %s unida a %s", source_order_id, target_order_id)
        return target_order_id

    def split_items(self, order_id: int, item_ids: Iterable[int]) -> int:
        """Move selected dishes into a new account. The original keeps the rest."""
        ids = [int(value) for value in item_ids]
        if not ids:
            raise ValidationError("Elige los platillos que se van a separar.")
        order = self.get(order_id)
        if order["status"] != "abierta":
            raise ValidationError("Solo se pueden dividir cuentas abiertas.")
        current = self.orders.items(order_id)
        if len(ids) >= len(current):
            raise ValidationError("Deja al menos un platillo en la cuenta original.")
        new_order_id = self.orders.create(kind="llevar", customer_name=f"División de la cuenta #{order_id}")
        with self.db.tx():
            self.orders.move_items(ids, new_order_id)
            self.orders.add_note(order_id, f"Se separó la cuenta #{new_order_id}")
        self.log.info("Cuenta %s dividida en %s", order_id, new_order_id)
        return new_order_id

    def split_even(self, total_cents: int, parts: int) -> list[int]:
        from lonchi.core.sales_math import split_evenly

        return split_evenly(total_cents, parts)

    def cancel_order(self, order_id: int) -> None:
        order = self.get(order_id)
        if order["status"] != "abierta":
            raise ValidationError("Solo se pueden cancelar cuentas abiertas.")
        with self.db.tx():
            self.orders.close(order_id, "cancelada")
        self.log.info("Cuenta %s cancelada", order_id)

    # --- Comandas ---------------------------------------------------------

    def kitchen_board(self) -> list[dict]:
        """Group pending kitchen items by order."""
        grouped: dict[int, dict] = {}
        for row in self.orders.kitchen_items():
            order_id = int(row["order_id"])
            board = grouped.setdefault(
                order_id,
                {
                    "order_id": order_id,
                    "kind": row["kind"],
                    "table_name": row["table_name"],
                    "customer_name": row["customer_name"],
                    "opened_at": row["opened_at"],
                    "items": [],
                },
            )
            board["items"].append(dict(row))
        return list(grouped.values())

    def set_item_status(self, item_id: int, status: str) -> None:
        if status not in {"pendiente", "preparando", "lista", "entregada"}:
            raise ValidationError("Ese estado de comanda no existe.")
        self.orders.set_item_status(item_id, status)

    def pending_items(self, order_id: int) -> list[dict]:
        return [
            item
            for item in self.items(order_id)
            if item["kitchen_status"] in {"pendiente", "preparando"}
        ]

    def mark_printed(self, item_ids: Iterable[int]) -> None:
        self.orders.mark_printed(item_ids)
