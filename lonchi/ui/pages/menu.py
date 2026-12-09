"""Platillos, paquetes, agotados y menú del día."""

from __future__ import annotations

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.models import today_iso
from lonchi.core.money import fmt
from lonchi.ui.dialogs import ProductDialog, ask_master, money_spin
from lonchi.ui.widgets import (
    confirm,
    connect,
    fill_table,
    heading,
    hint,
    make_button,
    selected_id,
    show_error,
    show_info,
    show_warning,
    table,
)


class MenuPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(heading("Platillos y menú del día", "Aquí cambias precios, fotos, paquetes y lo que se agotó."), 1)
        add = make_button("＋ Platillo nuevo", "primary", height=54)
        connect(add, self, self._new)
        header.addWidget(add)
        layout.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._products_tab(), "Platillos y paquetes")
        self.tabs.addTab(self._menu_tab(), "Menú del día")
        layout.addWidget(self.tabs, 1)
        self.refresh()

    # --- Platillos --------------------------------------------------------

    def _products_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Buscar platillo…")
        self.search.setMinimumHeight(46)
        self.search.textChanged.connect(self.refresh)
        bar.addWidget(self.search, 1)
        layout.addLayout(bar)
        self.products_table = table(["Nombre", "Categoría", "Precio", "Estado", "Paquete"], height=300)
        layout.addWidget(self.products_table, 1)
        buttons = QHBoxLayout()
        edit = make_button("✏ Editar", "primary", height=48)
        connect(edit, self, self._edit)
        sold_out = make_button("🚫 Agotado / disponible", height=48)
        connect(sold_out, self, self._toggle_sold_out)
        delete = make_button("Eliminar", "danger", height=48)
        connect(delete, self, self._delete)
        for button in (edit, sold_out, delete):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        layout.addWidget(hint("Un platillo agotado no se puede vender hasta que lo actives otra vez."))
        return page

    # --- Menú del día -----------------------------------------------------

    def _menu_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        add_row = QHBoxLayout()
        self.menu_product = QComboBox()
        self.menu_product.setMinimumHeight(46)
        add_row.addWidget(self.menu_product, 2)
        self.menu_price = money_spin()
        self.menu_price.setMinimumHeight(46)
        add_row.addWidget(self.menu_price, 1)
        add = make_button("＋ Poner en el menú de hoy", "primary", height=48)
        connect(add, self, self._add_to_menu)
        add_row.addWidget(add)
        layout.addLayout(add_row)
        self.menu_table = table(["Platillo", "Precio de hoy", "Disponible"], height=280)
        layout.addWidget(self.menu_table, 1)
        buttons = QHBoxLayout()
        remove = make_button("Quitar del menú", "danger", height=48)
        connect(remove, self, self._remove_from_menu)
        buttons.addWidget(remove)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addWidget(hint("El precio del menú del día se usa automáticamente al vender."))
        return page

    # --- Refrescar --------------------------------------------------------

    def refresh(self) -> None:
        products = self.ctx.catalog.list_products(search=self.search.text().strip() or None)
        rows = [
            [
                product["name"],
                product["category"],
                fmt(int(product["price_cents"])),
                "AGOTADO" if product["sold_out"] else "Disponible",
                "Sí" if product["is_package"] else "",
            ]
            for product in products
        ]
        self.products_table.setRowCount(len(rows))
        for row_index, values in enumerate(rows):
            for column, value in enumerate(values):
                from PySide6.QtWidgets import QTableWidgetItem

                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(products[row_index]["id"]))
                self.products_table.setItem(row_index, column, item)

        current = self.menu_product.currentData()
        self.menu_product.blockSignals(True)
        self.menu_product.clear()
        for product in self.ctx.catalog.list_products():
            self.menu_product.addItem(product["name"], int(product["id"]))
        index = self.menu_product.findData(current)
        if index >= 0:
            self.menu_product.setCurrentIndex(index)
        self.menu_product.blockSignals(False)
        self._load_menu()

    def _load_menu(self) -> None:
        entries = self.ctx.catalog.daily_menu(today_iso())
        self.menu_table.setRowCount(len(entries))
        for row_index, entry in enumerate(entries):
            from PySide6.QtWidgets import QTableWidgetItem

            values = [entry["name"], fmt(int(entry["price_cents"])), "Sí" if entry["available"] else "No"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(entry["product_id"]))
                self.menu_table.setItem(row_index, column, item)

    # --- Acciones ---------------------------------------------------------

    def _new(self) -> None:
        if not ask_master(self.ctx, self):
            return
        dialog = ProductDialog(self.ctx, self)
        if dialog.exec():
            self.refresh()

    def _edit(self) -> None:
        product_id = selected_id(self.products_table)
        if product_id is None:
            show_warning(self, "Toca el platillo que quieres editar.")
            return
        if not ask_master(self.ctx, self):
            return
        try:
            product = self.ctx.catalog.get(product_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        dialog = ProductDialog(self.ctx, self, product)
        if dialog.exec():
            self.refresh()

    def _toggle_sold_out(self) -> None:
        product_id = selected_id(self.products_table)
        if product_id is None:
            show_warning(self, "Toca el platillo.")
            return
        try:
            product = self.ctx.catalog.get(product_id)
            self.ctx.catalog.set_sold_out(product_id, not product["sold_out"])
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def _delete(self) -> None:
        product_id = selected_id(self.products_table)
        if product_id is None:
            show_warning(self, "Toca el platillo que quieres quitar.")
            return
        if not ask_master(self.ctx, self):
            return
        if not confirm(self, "Se quitará del menú. Las ventas viejas no se borran.", "Quitar platillo"):
            return
        try:
            deleted = self.ctx.catalog.delete_product(product_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        show_info(self, "Listo", "El platillo se borró." if deleted else "El platillo se ocultó del menú. Las ventas viejas siguen completas.")
        self.refresh()

    def _add_to_menu(self) -> None:
        product_id = self.menu_product.currentData()
        if not product_id:
            show_warning(self, "Primero registra un platillo.")
            return
        try:
            self.ctx.catalog.set_daily_menu(int(product_id), int(round(self.menu_price.value() * 100)))
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self._load_menu()

    def _remove_from_menu(self) -> None:
        product_id = selected_id(self.menu_table)
        if product_id is None:
            show_warning(self, "Toca el platillo del menú que quieres quitar.")
            return
        self.ctx.catalog.remove_daily_menu(product_id)
        self._load_menu()
