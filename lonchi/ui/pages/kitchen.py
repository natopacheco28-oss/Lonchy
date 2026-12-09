"""Comandas a cocina con estados y reimpresión."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.formats import format_time
from lonchi.core.models import KITCHEN_STATUS, ORDER_KINDS
from lonchi.ui.widgets import card, connect, heading, hint, label, make_button, show_info, show_warning


class KitchenPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(heading("Cocina", "Cada platillo avanza con un toque: pendiente, preparando, lista y entregada."), 1)
        refresh = make_button("🔄 Actualizar", height=50)
        connect(refresh, self, self.refresh)
        header.addWidget(refresh)
        layout.addLayout(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.host = QWidget()
        self.board = QVBoxLayout(self.host)
        self.board.setSpacing(12)
        self.board.setContentsMargins(2, 2, 2, 2)
        self.scroll.setWidget(self.host)
        layout.addWidget(self.scroll, 1)
        self.empty = hint("")
        layout.addWidget(self.empty)
        self.timer = QTimer(self)
        self.timer.setInterval(15000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def refresh(self) -> None:
        while self.board.count():
            item = self.board.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        entries = self.ctx.orders.kitchen_board()
        self.empty.setText(
            "No hay comandas pendientes. Cuando abras una cuenta, aquí aparece lo que hay que cocinar."
            if not entries
            else ""
        )
        for entry in entries:
            frame, box = card(14, 8)
            head = QHBoxLayout()
            kind = ORDER_KINDS.get(entry["kind"], entry["kind"])
            place = entry["table_name"] or entry["customer_name"] or kind
            title = label(f"Cuenta #{entry['order_id']} · {place}", "h2")
            head.addWidget(title)
            head.addStretch(1)
            head.addWidget(label(format_time(entry["opened_at"]), "hint"))
            print_button = make_button("🖨 Comanda", "ghost", height=40)
            connect(print_button, self, lambda e=entry: self._print(e))
            head.addWidget(print_button)
            box.addLayout(head)
            for item in entry["items"]:
                row = QHBoxLayout()
                text = label(f"{item['qty']} x {item['name']}", wrap=True)
                text.setMinimumWidth(260)
                row.addWidget(text, 1)
                if item["notes"]:
                    row.addWidget(label(f"📝 {item['notes']}", "hint"), 1)
                status_button = make_button(KITCHEN_STATUS.get(item["kitchen_status"], item["kitchen_status"]), height=40)
                status_button.setMinimumWidth(150)
                if item["kitchen_status"] == "preparando":
                    status_button.setStyleSheet("background:#E7F0FB;border-color:#1C7ED6;color:#1C7ED6;font-weight:700")
                elif item["kitchen_status"] == "pendiente":
                    status_button.setStyleSheet("background:#FDEBDD;border-color:#E8590C;color:#E8590C;font-weight:700")
                connect(status_button, self, lambda i=item: self._next_status(i))
                row.addWidget(status_button)
                box.addLayout(row)
            self.board.addWidget(frame)
        self.board.addStretch(1)

    def _next_status(self, item: dict) -> None:
        order = ["pendiente", "preparando", "lista", "entregada"]
        current = item["kitchen_status"]
        index = order.index(current) if current in order else 0
        next_status = order[min(index + 1, len(order) - 1)]
        self.ctx.orders.set_item_status(int(item["id"]), next_status)
        self.refresh()

    def _print(self, entry: dict) -> None:
        items = [item for item in entry["items"]]
        if not items:
            show_warning(self, "Esa cuenta no tiene platillos pendientes.")
            return
        data = self.ctx.comanda_bytes(int(entry["order_id"]), items)
        path = self.ctx.printer.save(data, f"comanda-{entry['order_id']}")
        show_info(self, "Comanda guardada", f"Archivo listo para la impresora:\n{path}")
