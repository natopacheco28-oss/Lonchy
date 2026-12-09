"""Catálogo: platillos, paquetes, menú del día y agotados."""

from __future__ import annotations

from lonchi.core.errors import NotFoundError, ValidationError
from lonchi.core.models import today_iso
from lonchi.data.repos import ProductRepo, SettingsRepo


class CatalogService:
    def __init__(self, db):
        self.db = db
        self.products = ProductRepo(db)

    def list_products(self, category: str | None = None, search: str | None = None) -> list[dict]:
        return [dict(row) for row in self.products.list(category, search)]

    def get(self, product_id: int) -> dict:
        try:
            return dict(self.products.get(product_id))
        except KeyError as exc:
            raise NotFoundError("Ese platillo ya no existe. Actualiza la pantalla.") from exc

    def categories(self) -> list[str]:
        return self.products.categories()

    def save_product(
        self,
        product_id: int | None,
        name: str,
        category: str,
        price_cents: int,
        photo_path: str | None = None,
        is_package: bool = False,
        components: list[tuple[str, int, int | None]] | None = None,
    ) -> int:
        name = (name or "").strip()
        category = (category or "").strip() or "Comida"
        if not name:
            raise ValidationError("Escribe el nombre del platillo.")
        if price_cents < 0:
            raise ValidationError("El precio no puede ser negativo.")
        if product_id is None:
            new_id = self.products.create(name, category, price_cents, photo_path, is_package)
        else:
            self.products.update(
                product_id,
                name=name,
                category=category,
                price_cents=price_cents,
                photo_path=photo_path,
                is_package=1 if is_package else 0,
            )
            new_id = product_id
        if is_package:
            self.products.replace_components(new_id, components or [])
        return new_id

    def set_sold_out(self, product_id: int, sold_out: bool) -> None:
        self.products.set_sold_out(product_id, sold_out)

    def delete_product(self, product_id: int) -> bool:
        """Delete when unused; otherwise hide it to keep old tickets intact."""
        if self.products.used_in_orders(product_id):
            self.products.update(product_id, active=0)
            return False
        self.products.delete(product_id)
        return True

    def components(self, product_id: int) -> list[dict]:
        return [dict(row) for row in self.products.components(product_id)]

    # --- Menú del día -----------------------------------------------------

    def daily_menu(self, menu_date: str | None = None) -> list[dict]:
        return [dict(row) for row in self.products.daily_menu(menu_date or today_iso())]

    def set_daily_menu(self, product_id: int, price_cents: int, menu_date: str | None = None, available: bool = True) -> None:
        if price_cents < 0:
            raise ValidationError("El precio no puede ser negativo.")
        self.products.upsert_daily_menu(menu_date or today_iso(), product_id, price_cents, available)

    def remove_daily_menu(self, product_id: int, menu_date: str | None = None) -> None:
        self.products.remove_daily_menu(menu_date or today_iso(), product_id)

    def price_for(self, product_id: int, menu_date: str | None = None) -> int:
        """Price of the day when the dish is on today's menu, otherwise list price."""
        menu_price = self.products.daily_menu_price(product_id, menu_date or today_iso())
        if menu_price is not None:
            return menu_price
        return int(self.get(product_id)["price_cents"])

    def business_name(self) -> str:
        return SettingsRepo(self.db).get("business_name", "Mi lonchería")
