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
from lonchi.ui.widgets import connect, heading, hint, make_button, show_info


class SalePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)
        layout.addWidget(heading("¡Vamos a vender!", "Toca un platillo y se agrega a la cuenta. Todo se guarda solo."))

        toolbar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Buscar platillo…")
        self.search.setMinimumHeight(52)
        self.search.textChanged.connect(self.refresh)
        self.category = QComboBox()
        self.category.setMinimumHeight(52)
        self.category.setMinimumWidth(200)
        self.category.currentTextChanged.connect(self.refresh)
        toolbar.addWidget(self.search, 3)
        toolbar.addWidget(self.category, 1)
        takeaway = make_button("🥡 Para llevar", height=52)
        takeaway.setCheckable(True)
        takeaway.toggled.connect(self._toggle_takeaway)
        toolbar.addWidget(takeaway)
        layout.addLayout(toolbar)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(10)
        self.grid.setContentsMargins(2, 2, 2, 2)
        self.scroll.setWidget(self.grid_host)
        body.addWidget(self.scroll, 1)

        self.account = AccountPanel(ctx, kind="mostrador")
        self.account.setFixedWidth(430)
        self.account.paid.connect(self._on_paid)
        self.account.changed.connect(self.refresh)
        body.addWidget(self.account)
        layout.addLayout(body, 1)
        self.empty_label = hint("")
        layout.addWidget(self.empty_label)
        self.refresh()

    def _toggle_takeaway(self, checked: bool) -> None:
        if self.account.order_id:
            hint_text = "El cambio de tipo se aplica a la próxima cuenta."
            self.empty_label.setText(hint_text)
            return
        self.account.configure("llevar" if checked else "mostrador")

    def _on_paid(self, order_id: int) -> None:
        self.refresh()

    def refresh(self) -> None:
        categories = ["Todos"] + self.ctx.catalog.categories()
        current = self.category.currentText()
        if self.category.count() != len(categories):
            self.category.blockSignals(True)
            self.category.clear()
            self.category.addItems(categories)
            index = self.category.findText(current)
            self.category.setCurrentIndex(index if index >= 0 else 0)
            self.category.blockSignals(False)
        products = self.ctx.catalog.list_products(
            self.category.currentText(), self.search.text().strip() or None
        )
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not products:
            self.empty_label.setText("No encontramos platillos con esa búsqueda. Prueba con otra palabra.")
            self.account.refresh()
            return
        self.empty_label.setText("")
        columns = 3
        for index, product in enumerate(products):
            button = make_button("", height=112)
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
