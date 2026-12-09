"""Inventario opcional: insumos, recetas y existencias."""

from __future__ import annotations

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.formats import format_datetime
from lonchi.core.money import fmt
from lonchi.ui.dialogs import money_spin
from lonchi.ui.widgets import (
    connect,
    heading,
    hint,
    label,
    make_button,
    selected_id,
    show_error,
    show_info,
    show_warning,
    table,
)


class ItemDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Insumo nuevo")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        form = QFormLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Ejemplo: tortillas, jitomate, refrescos")
        self.unit_input = QLineEdit("pieza")
        self.stock_input = QLineEdit("0")
        self.min_input = QLineEdit("0")
        self.cost_input = money_spin()
        form.addRow("Nombre", self.name_input)
        form.addRow("Unidad", self.unit_input)
        form.addRow("Existencia inicial", self.stock_input)
        form.addRow("Mínimo para avisar", self.min_input)
        form.addRow("Costo por unidad", self.cost_input)
        layout.addLayout(form)
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        save.setMinimumHeight(48)
        cancel.setMinimumHeight(48)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)

    def _save(self) -> None:
        try:
            stock = float(self.stock_input.text() or 0)
            minimum = float(self.min_input.text() or 0)
        except ValueError:
            show_error(self, "Escribe cantidades con números, por ejemplo 10 o 2.5.")
            return
        try:
            self.ctx.inventory.create_item(
                self.name_input.text(),
                self.unit_input.text(),
                stock,
                minimum,
                int(round(self.cost_input.value() * 100)),
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class RecipeDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Receta del platillo")
        self.setMinimumSize(620, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.addWidget(label("¿Qué insumos gasta este platillo?", "h2"))
        self.product_combo = QComboBox()
        self.product_combo.setMinimumHeight(46)
        for product in ctx.catalog.list_products():
            self.product_combo.addItem(product["name"], int(product["id"]))
        self.product_combo.currentIndexChanged.connect(self._load)
        layout.addWidget(self.product_combo)
        self.table = table(["Insumo", "Cantidad", "Unidad"], height=240)
        layout.addWidget(self.table, 1)
        add_row = QHBoxLayout()
        self.item_combo = QComboBox()
        self.item_combo.setMinimumHeight(44)
        for item in ctx.inventory.items():
            self.item_combo.addItem(f"{item['name']} ({item['unit']})", int(item["id"]))
        self.qty_input = QLineEdit("1")
        self.qty_input.setMaximumWidth(100)
        add = make_button("＋ Agregar insumo", height=44)
        connect(add, self, self._add_row)
        add_row.addWidget(self.item_combo, 2)
        add_row.addWidget(self.qty_input, 1)
        add_row.addWidget(add)
        layout.addLayout(add_row)
        layout.addWidget(hint("Si no hay receta, el inventario no descuenta nada al vender."))
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton("Guardar receta", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        save.setMinimumHeight(50)
        cancel.setMinimumHeight(50)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)
        self._rows: list[tuple[int, float]] = []
        self._load()

    def _load(self) -> None:
        product_id = self.product_combo.currentData()
        self._rows = []
        if not product_id:
            self.table.setRowCount(0)
            return
        for ingredient in self.ctx.inventory.recipe(int(product_id)):
            self._rows.append((int(ingredient["item_id"]), float(ingredient["qty"])))
        self._draw()

    def _draw(self) -> None:
        items = {int(item["id"]): item for item in self.ctx.inventory.items()}
        self.table.setRowCount(len(self._rows))
        for row_index, (item_id, qty) in enumerate(self._rows):
            item = items.get(item_id, {"name": "?", "unit": ""})
            self.table.setItem(row_index, 0, QTableWidgetItem(item["name"]))
            self.table.setItem(row_index, 1, QTableWidgetItem(f"{qty:g}"))
            self.table.setItem(row_index, 2, QTableWidgetItem(item["unit"]))

    def _add_row(self) -> None:
        item_id = self.item_combo.currentData()
        if not item_id:
            show_warning(self, "Primero registra un insumo.")
            return
        try:
            qty = float(self.qty_input.text() or 1)
        except ValueError:
            show_error(self, "Escribe una cantidad válida.")
            return
        if qty <= 0:
            show_error(self, "La cantidad debe ser mayor que cero.")
            return
        self._rows.append((int(item_id), qty))
        self._draw()

    def _save(self) -> None:
        product_id = self.product_combo.currentData()
        if not product_id:
            return
        try:
            self.ctx.inventory.set_recipe(int(product_id), self._rows)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class InventoryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(heading("Inventario", "Opcional: controla insumos y recetas. Puedes apagarlo sin problema."), 1)
        add = make_button("＋ Insumo nuevo", "primary", height=52)
        connect(add, self, self._new_item)
        header.addWidget(add)
        layout.addLayout(header)

        self.items_table = table(["Insumo", "Unidad", "Existencia", "Mínimo", "Costo", "Valor"], stretch_column=0, height=320)
        layout.addWidget(self.items_table, 1)

        buttons = QHBoxLayout()
        entry = make_button("＋ Entrada", height=48)
        connect(entry, self, lambda: self._movement("entrada"))
        exit_button = make_button("− Salida", height=48)
        connect(exit_button, self, lambda: self._movement("salida"))
        adjust = make_button("✎ Ajuste de conteo", height=48)
        connect(adjust, self, lambda: self._movement("ajuste"))
        recipe = make_button("🍽 Receta", height=48)
        connect(recipe, self, self._recipe)
        history = make_button("📜 Movimientos", height=48)
        connect(history, self, self._history)
        for button in (entry, exit_button, adjust, recipe, history):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.alert_label = hint("")
        layout.addWidget(self.alert_label)
        self.refresh()

    def refresh(self) -> None:
        items = self.ctx.inventory.items()
        self.items_table.setRowCount(len(items))
        for row_index, item in enumerate(items):
            value = int(item["cost_cents"]) * float(item["stock"])
            values = [
                item["name"],
                item["unit"],
                f"{float(item['stock']):g}",
                f"{float(item['min_stock']):g}",
                fmt(int(item["cost_cents"])),
                fmt(int(round(value))),
            ]
            for column, value_text in enumerate(values):
                widget = QTableWidgetItem(str(value_text))
                if column == 0:
                    widget.setData(Qt.ItemDataRole.UserRole, int(item["id"]))
                self.items_table.setItem(row_index, column, widget)
        low = self.ctx.inventory.low_stock()
        self.alert_label.setText(
            "⚠ Se está acabando: " + ", ".join(item["name"] for item in low)
            if low
            else "Todo el inventario está por encima del mínimo."
        )

    def _new_item(self) -> None:
        if ItemDialog(self.ctx, self).exec():
            self.refresh()

    def _movement(self, kind: str) -> None:
        item_id = selected_id(self.items_table)
        if item_id is None:
            show_warning(self, "Toca el insumo.")
            return
        item = self.ctx.inventory.get(item_id)
        titles = {"entrada": "Entrada de insumo", "salida": "Salida de insumo", "ajuste": "Ajuste de conteo"}
        prompts = {
            "entrada": f"¿Cuánto {item['name']} llegó?",
            "salida": f"¿Cuánto {item['name']} salió?",
            "ajuste": f"¿Cuánto {item['name']} hay contando?",
        }
        qty, ok = QInputDialog.getDouble(self, titles[kind], prompts[kind], 0, 0, 999999, 3)
        if not ok or qty <= 0:
            return
        note, ok = QInputDialog.getText(self, titles[kind], "Nota (opcional)")
        if not ok:
            return
        try:
            self.ctx.inventory.add_movement(item_id, qty, kind, note)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def _recipe(self) -> None:
        if not self.ctx.inventory.items():
            show_warning(self, "Primero registra insumos para poder hacer recetas.")
            return
        RecipeDialog(self.ctx, self).exec()

    def _history(self) -> None:
        item_id = selected_id(self.items_table)
        if item_id is None:
            show_warning(self, "Toca el insumo.")
            return
        item = self.ctx.inventory.get(item_id)
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Movimientos de {item['name']}")
        dialog.setMinimumSize(620, 460)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.addWidget(label(f"{item['name']}", "h1"))
        widget = table(["Fecha", "Tipo", "Cantidad", "Nota"], height=280)
        movements = self.ctx.inventory.movements(item_id)
        widget.setRowCount(len(movements))
        for row_index, movement in enumerate(movements):
            values = [
                format_datetime(movement["created_at"]),
                movement["kind"].title(),
                f"{float(movement['qty']):+g}",
                movement["note"] or "",
            ]
            for column, value in enumerate(values):
                widget.setItem(row_index, column, QTableWidgetItem(str(value)))
        layout.addWidget(widget, 1)
        close = make_button("Cerrar")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()
