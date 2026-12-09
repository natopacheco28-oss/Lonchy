"""Ventas cobradas del día, con reimpresión de ticket."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QTableWidgetItem, QVBoxLayout, QWidget

from lonchi.core.formats import format_time
from lonchi.core.models import ORDER_KINDS, PAYMENT_METHODS
from lonchi.core.money import fmt
from lonchi.ui.dialogs import TicketActions
from lonchi.ui.widgets import (
    connect,
    heading,
    hint,
    make_button,
    selected_id,
    show_error,
    show_info,
    show_warning,
    table,
)


class HistoryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(
            heading(
                "Ventas del día",
                "Aquí ves todo lo que ya se cobró hoy. Toca una venta para reimprimir su ticket.",
            ),
            1,
        )
        refresh = make_button("🔄 Actualizar", height=40)
        connect(refresh, self, self.refresh)
        header.addWidget(refresh)
        layout.addLayout(header)

        self.orders_table = table(
            ["#", "Hora", "Tipo", "Cliente", "Pago", "Total"], stretch_column=3, height=300
        )
        layout.addWidget(self.orders_table, 1)

        self.orders_table.doubleClicked.connect(lambda *_: self._detail())
        actions = QHBoxLayout()
        detail = make_button("📋 Ver detalle", height=40)
        connect(detail, self, self._detail)
        reprint = make_button("🖨 Reimprimir ticket", "primary", height=40)
        connect(reprint, self, self._reprint)
        actions.addWidget(detail)
        actions.addWidget(reprint)
        actions.addStretch(1)
        self.summary = hint("")
        actions.addWidget(self.summary)
        layout.addLayout(actions)
        layout.addWidget(hint("El ticket reimpreso no cambia la venta: sólo vuelve a salir en papel."))
        self.refresh()

    def refresh(self) -> None:
        orders = self.ctx.orders.history()
        self.orders_table.setRowCount(len(orders))
        for index, order in enumerate(orders):
            methods = [
                PAYMENT_METHODS.get(method, method)
                for method in str(order.get("methods") or "").split(",")
                if method
            ]
            place = ORDER_KINDS.get(str(order.get("kind")), str(order.get("kind")))
            if order.get("table_name"):
                place = f"{place} · {order['table_name']}"
            values = [
                f"#{order['id']}",
                format_time(order.get("closed_at")),
                place,
                order.get("customer_name") or "",
                ", ".join(methods),
                fmt(int(order.get("subtotal_cents") or 0)),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(order["id"]))
                self.orders_table.setItem(index, column, item)
        total = sum(int(order.get("subtotal_cents") or 0) for order in orders)
        self.summary.setText(f"{len(orders)} ventas · {fmt(total)}" if orders else "Sin ventas hoy")

    def _detail(self) -> None:
        order_id = selected_id(self.orders_table)
        if order_id is None:
            show_warning(self, "Toca la venta que quieres ver.")
            return
        try:
            payload = self.ctx.ticket_payload(order_id)
        except Exception as exc:  # noqa: BLE001 - show the reason instead of closing
            show_error(self, str(exc))
            return
        order = payload["order"]
        items = payload["items"]
        payments = payload["payments"]
        lines = [f"Venta #{order_id}", ""]
        if not items:
            lines.append("Sin platillos registrados.")
        for item in items:
            lines.append(
                f"{int(item['qty'])} x {item['name']}  —  "
                f"{fmt(int(item['qty']) * int(item['unit_price_cents']))}"
            )
            if item.get("notes"):
                lines.append(f"   Nota: {item['notes']}")
        lines.append("")
        lines.append(f"Subtotal: {fmt(payload['subtotal_cents'])}")
        if payload["tip_cents"]:
            lines.append(f"Propina: {fmt(payload['tip_cents'])}")
        lines.append(f"TOTAL: {fmt(payload['total_cents'])}")
        if payments:
            lines.append("")
            lines.append("Pagos:")
            for payment in payments:
                name = PAYMENT_METHODS.get(payment.get("method", ""), payment.get("method", ""))
                lines.append(f"  {name}: {fmt(int(payment.get('amount_cents', 0)))}")
                if payment.get("change_cents"):
                    lines.append(f"  Cambio: {fmt(int(payment['change_cents']))}")
        show_info(self, "Detalle de la venta", "\n".join(lines))

    def _reprint(self) -> None:
        order_id = selected_id(self.orders_table)
        if order_id is None:
            show_warning(self, "Toca la venta que quieres reimprimir.")
            return
        message = TicketActions.deliver(self.ctx, order_id, True)
        show_info(self, "Ticket", message)
