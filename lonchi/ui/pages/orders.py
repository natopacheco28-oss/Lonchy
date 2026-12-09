"""Pedidos para llevar y a domicilio."""

from __future__ import annotations

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.formats import format_time
from lonchi.core.money import fmt
from lonchi.ui.pages.tables import AccountDialog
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


class DeliveryDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.order_id: int | None = None
        self.setWindowTitle("Pedido a domicilio")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        form = QFormLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nombre de quien pide")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Teléfono")
        self.address_input = QLineEdit()
        self.address_input.setPlaceholderText("Calle, número y referencias")
        form.addRow("Cliente", self.name_input)
        form.addRow("Teléfono", self.phone_input)
        form.addRow("Domicilio", self.address_input)
        layout.addLayout(form)
        layout.addWidget(hint("El pedido se puede cobrar al entregar. Se guarda en la lista de pedidos."))
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        accept = buttons.addButton("Crear pedido", QDialogButtonBox.ButtonRole.AcceptRole)
        accept.setObjectName("primary")
        accept.setMinimumHeight(50)
        cancel.setMinimumHeight(50)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)

    def _save(self) -> None:
        try:
            self.order_id = self.ctx.orders.start_order(
                kind="domicilio",
                customer_name=self.name_input.text(),
                phone=self.phone_input.text(),
                address=self.address_input.text(),
                staff_id=self.ctx.staff.id if self.ctx.staff else None,
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class OrdersPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(heading("Pedidos para llevar y a domicilio", "Aquí ves los pedidos abiertos y puedes cobrarlos."), 1)
        to_go = make_button("🥡 Para llevar", height=50)
        connect(to_go, self, lambda: self._new("llevar"))
        home = make_button("🛵 A domicilio", height=50)
        connect(home, self, self._new_delivery)
        header.addWidget(to_go)
        header.addWidget(home)
        layout.addLayout(header)

        self.orders_table = table(["#", "Tipo", "Cliente", "Domicilio", "Total", "Hora"], stretch_column=3, height=300)
        layout.addWidget(self.orders_table, 1)

        actions = QHBoxLayout()
        open_button = make_button("Abrir cuenta", "primary", height=50)
        connect(open_button, self, self._open)
        cancel_button = make_button("Cancelar pedido", "danger", height=50)
        connect(cancel_button, self, self._cancel)
        refresh = make_button("🔄 Actualizar", height=50)
        connect(refresh, self, self.refresh)
        actions.addWidget(open_button)
        actions.addWidget(cancel_button)
        actions.addStretch(1)
        actions.addWidget(refresh)
        layout.addLayout(actions)
        self.summary = hint("")
        layout.addWidget(self.summary)
        self.refresh()

    def refresh(self) -> None:
        orders = [order for order in self.ctx.orders.open_orders() if order["kind"] in ("llevar", "domicilio")]
        rows = [
            [
                f"#{order['id']}",
                "Para llevar" if order["kind"] == "llevar" else "A domicilio",
                order["customer_name"] or "",
                order["address"] or "",
                fmt(int(order["subtotal_cents"])),
                format_time(order["opened_at"]),
            ]
            for order in orders
        ]
        self.orders_table.setRowCount(len(rows))
        for row_index, values in enumerate(rows):
            for column, value in enumerate(values):
                from PySide6.QtWidgets import QTableWidgetItem

                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(values[0].lstrip("#")))
                self.orders_table.setItem(row_index, column, item)
        total = sum(int(order["subtotal_cents"]) for order in orders)
        self.summary.setText(f"{len(orders)} pedidos abiertos · {fmt(total)} por cobrar" if orders else "No hay pedidos abiertos.")

    def _new(self, kind: str) -> None:
        try:
            order_id = self.ctx.orders.start_order(kind=kind, staff_id=self.ctx.staff.id if self.ctx.staff else None)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        AccountDialog(self.ctx, kind, order_id=order_id, parent=self).exec()
        self.refresh()

    def _new_delivery(self) -> None:
        dialog = DeliveryDialog(self.ctx, self)
        if not dialog.exec() or not dialog.order_id:
            return
        AccountDialog(self.ctx, "domicilio", order_id=dialog.order_id, parent=self).exec()
        self.refresh()

    def _open(self) -> None:
        from PySide6.QtWidgets import QTableWidgetItem  # noqa: F401

        order_id = selected_id(self.orders_table, 0)
        if order_id is None:
            show_warning(self, "Toca el pedido que quieres abrir.")
            return
        try:
            order = self.ctx.orders.get(order_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        AccountDialog(self.ctx, order["kind"], order_id=order_id, parent=self).exec()
        self.refresh()

    def _cancel(self) -> None:
        order_id = selected_id(self.orders_table, 0)
        if order_id is None:
            show_warning(self, "Toca el pedido que quieres cancelar.")
            return
        if not confirm(self, f"¿Cancelar el pedido #{order_id}?", "Cancelar pedido"):
            return
        try:
            self.ctx.orders.cancel_order(order_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()
