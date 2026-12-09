"""Venta rápida: categorías, búsqueda, fotos y cuenta."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.money import fmt
from lonchi.ui.account import AccountPanel
from lonchi.ui.widgets import connect, heading, hint, make_button


class SalePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(heading("¡Vamos a vender!", "Toca un platillo y se agrega a la cuenta. Todo se guarda solo."))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Buscar platillo…")
        self.search.setMinimumHeight(38)
        self.search.textChanged.connect(self.refresh)
        self.category = QComboBox()
        self.category.setMinimumHeight(38)
        self.category.setMinimumWidth(150)
        self.category.setPlaceholderText("Categoría")
        self.category.addItem("Elige una categoría…", "")
        self.category.currentTextChanged.connect(self.refresh)
        toolbar.addWidget(self.search, 3)
        toolbar.addWidget(self.category, 1)
        layout.addLayout(toolbar)

        body = QHBoxLayout()
        body.setSpacing(10)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(6)
        self.grid.setContentsMargins(2, 2, 2, 2)
        self.scroll.setWidget(self.grid_host)
        body.addWidget(self.scroll, 1)

        self.account = AccountPanel(ctx, kind="mostrador")
        self.account.setMinimumWidth(340)
        self.account.setMaximumWidth(400)
        self.account.paid.connect(self._on_paid)
        self.account.changed.connect(self.refresh)
        body.addWidget(self.account)
        layout.addLayout(body, 1)
        self.empty_label = hint("")
        layout.addWidget(self.empty_label)
        self.refresh()

    def _on_paid(self, order_id: int) -> None:
        self.refresh()

    def refresh(self) -> None:
        categories = self.ctx.catalog.categories()
        current = self.category.currentText()
        if self.category.count() != len(categories) + 1:
            self.category.blockSignals(True)
            self.category.clear()
            self.category.addItem("Elige una categoría…", "")
            for name in categories:
                self.category.addItem(name, name)
            index = self.category.findData(current)
            self.category.setCurrentIndex(max(index, 0))
            self.category.blockSignals(False)
        chosen = self.category.currentData() or None
        products = self.ctx.catalog.list_products(chosen, self.search.text().strip() or None)
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not products:
            self.empty_label.setText("No encontramos platillos con esa búsqueda. Prueba con otra palabra.")
            self.account.refresh()
            return
        self.empty_label.setText("")
        columns = 3
        for index, product in enumerate(products):
            button = make_button("", height=76)
            button.setObjectName("tileSoldOut" if product["sold_out"] else "tile")
            button.setMinimumWidth(150)
            text = f"{product['name']}\n{fmt(int(product['price_cents']))}"
            if product["sold_out"]:
                text = f"{product['name']}\nAGOTADO"
            button.setText(text)
            photo = product.get("photo_path")
            if photo and Path(photo).exists():
                button.setIcon(QIcon(str(photo)))
                button.setIconSize(QSize(52, 52))
            button.setEnabled(not product["sold_out"])
            button.setToolTip("Se agotó hoy" if product["sold_out"] else f"Agregar {product['name']}")
            connect(button, self, lambda p=int(product["id"]): self.account.add_product(p))
            self.grid.addWidget(button, index // columns, index % columns)
        self.grid.setRowStretch(self.grid.rowCount(), 1)
        self.account.refresh()
