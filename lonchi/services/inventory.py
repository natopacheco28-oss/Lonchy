"""Inventario opcional: insumos, recetas y descuento automático al vender."""

from __future__ import annotations

import logging

from lonchi.core.errors import NotFoundError, ValidationError
from lonchi.data.repos import InventoryRepo, OrderRepo, SettingsRepo


class InventoryService:
    def __init__(self, db):
        self.db = db
        self.inventory = InventoryRepo(db)
        self.orders = OrderRepo(db)
        self.settings = SettingsRepo(db)
        self.log = logging.getLogger("lonchi.inventory")

    def enabled(self) -> bool:
        return self.settings.get("inventory_enabled", "1") == "1"

    def set_enabled(self, value: bool) -> None:
        self.settings.set("inventory_enabled", "1" if value else "0")

    def items(self) -> list[dict]:
        return [dict(row) for row in self.inventory.items()]

    def low_stock(self) -> list[dict]:
        return [dict(row) for row in self.inventory.low_stock()]

    def get(self, item_id: int) -> dict:
        try:
            return dict(self.inventory.get(item_id))
        except KeyError as exc:
            raise NotFoundError("Ese insumo no existe. Actualiza la pantalla.") from exc

    def create_item(self, name: str, unit: str = "pieza", stock: float = 0.0, min_stock: float = 0.0, cost_cents: int = 0) -> int:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Escribe el nombre del insumo.")
        if stock < 0 or min_stock < 0:
            raise ValidationError("Las cantidades no pueden ser negativas.")
        return self.inventory.create(name, (unit or "pieza").strip(), float(stock), float(min_stock), cost_cents)

    def update_item(self, item_id: int, name: str | None = None, unit: str | None = None, min_stock: float | None = None, cost_cents: int | None = None) -> None:
        self.get(item_id)
        self.inventory.update(item_id, name, unit, min_stock, cost_cents)

    def add_movement(self, item_id: int, qty: float, kind: str, note: str = "") -> int:
        if kind not in {"entrada", "salida", "ajuste"}:
            raise ValidationError("Elige el tipo de movimiento.")
        if qty <= 0:
            raise ValidationError("La cantidad debe ser mayor que cero.")
        item = self.get(item_id)
        if kind == "entrada":
            delta = qty
        elif kind == "salida":
            if qty > float(item["stock"]):
                raise ValidationError(f"No hay suficiente {item['name']} en existencia.")
            delta = -qty
        else:  # ajuste: qty is the new stock
            delta = qty - float(item["stock"])
        if float(item["stock"]) + delta < 0:
            raise ValidationError("El inventario no puede quedar en números negativos.")
        return self.inventory.add_movement(item_id, delta, kind, note.strip())

    def movements(self, item_id: int) -> list[dict]:
        return [dict(row) for row in self.inventory.movements(item_id)]

    def recipe(self, product_id: int) -> list[dict]:
        return [dict(row) for row in self.inventory.ingredients(product_id)]

    def set_recipe(self, product_id: int, rows: list[tuple[int, float]]) -> None:
        for item_id, qty in rows:
            if qty <= 0:
                raise ValidationError("Las cantidades de la receta deben ser mayores que cero.")
            self.get(item_id)
        self.inventory.set_ingredients(product_id, rows)

    def deduct_for_order(self, order_id: int) -> list[tuple[int, float]]:
        """Subtract recipe quantities for a paid order. Returns (item_id, qty)."""
        if not self.enabled():
            return []
        consumed: dict[int, float] = {}
        for line in self.orders.items(order_id):
            if line["product_id"] is None:
                continue
            for ingredient in self.inventory.ingredients(int(line["product_id"])):
                total = float(ingredient["qty"]) * int(line["qty"])
                consumed[int(ingredient["item_id"])] = consumed.get(int(ingredient["item_id"]), 0.0) + total
        if not consumed:
            return []
        with self.db.tx():
            for item_id, qty in consumed.items():
                self.inventory.add_movement(item_id, -qty, "venta", f"Venta de la cuenta #{order_id}")
        self.log.info("Inventario descontado cuenta=%s insumos=%s", order_id, len(consumed))
        return list(consumed.items())

    def inventory_value(self) -> int:
        return sum(int(row["cost_cents"]) * int(float(row["stock"])) for row in self.items())
