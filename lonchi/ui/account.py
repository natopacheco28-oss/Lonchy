"""Panel de cuenta reutilizable: carrito, cantidades, notas, cocina y cobro."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.money import fmt
from lonchi.ui.dialogs import PaymentDialog
from lonchi.ui.widgets import (
    connect,
    hint,
    label,
    make_button,
    selected_id,
    show_error,
    show_info,
    show_warning,
    table,
)


class AccountPanel(QFrame):
    """One order at a time. Creates the order on the first dish."""

    paid = Signal(int)
    changed = Signal()

    def __init__(
        self,
        ctx,
        kind: str = "mostrador",
        table_id: int | None = None,
        order_id: int | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.ctx = ctx
        self.kind = kind
        self.table_id = table_id
        self.order_id = order_id
        self.customer_name: str | None = None
        self.address: str | None = None
        self.phone: str | None = None
        self.setObjectName("card")
        self._build()
        self.refresh()

    # --- Construcción -----------------------------------------------------

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(7)

        head = QHBoxLayout()
        title = label("TU CUENTA", "h2")
        head.addWidget(title)
        head.addStretch(1)
        self.order_badge = label("Nueva", "badge")
        head.addWidget(self.order_badge)
        layout.addLayout(head)
        self.context_label = label("", "hint")
        layout.addWidget(self.context_label)

        self.items_table = table(["Platillo", "Cant.", "Importe"], stretch_column=0)
        self.items_table.setMinimumHeight(150)
        self.items_table.doubleClicked.connect(lambda: self._plus())
        layout.addWidget(self.items_table, 1)

        qty_row = QHBoxLayout()
        qty_row.setSpacing(8)
        for text, action in (("− 1", self._minus), ("+ 1", self._plus), ("Nota", self._note), ("Quitar", self._remove)):
            button = make_button(text, height=40)
            connect(button, self, action)
            qty_row.addWidget(button)
        layout.addLayout(qty_row)

        extras = QHBoxLayout()
        extras.setSpacing(6)
        custom = make_button("＋ Otro concepto", "ghost", height=34)
        connect(custom, self, self._add_custom)
        extras.addWidget(custom)
        clear = make_button("Vaciar", "ghost", height=34)
        connect(clear, self, self._clear)
        extras.addWidget(clear)
        layout.addLayout(extras)

        totals = QHBoxLayout()
        self.subtotal_label = label(fmt(0), "hint")
        totals.addWidget(self.subtotal_label)
        totals.addStretch(1)
        total_row = QHBoxLayout()
        total_row.addWidget(label("TOTAL", "h2"))
        total_row.addStretch(1)
        self.total_label = QLabel(fmt(0))
        self.total_label.setObjectName("total")
        total_row.addWidget(self.total_label)
        layout.addLayout(total_row)

        kitchen = make_button("👨‍🍳 Mandar a cocina", height=46)
        connect(kitchen, self, self._send_kitchen)
        layout.addWidget(kitchen)
        pay = make_button("✓ COBRAR", "success", height=58)
        connect(pay, self, self._pay)
        layout.addWidget(pay)

    # --- Cuenta -----------------------------------------------------------

    def configure(self, kind: str, table_id: int | None = None, customer_name: str | None = None, address: str | None = None, phone: str | None = None) -> None:
        self.kind = kind
        self.table_id = table_id
        self.customer_name = customer_name
        self.address = address
        self.phone = phone
        self.refresh()

    def set_order(self, order_id: int | None) -> None:
        self.order_id = order_id
        self.refresh()

    def _ensure_order(self) -> int:
        if self.order_id:
            try:
                order = self.ctx.orders.get(self.order_id)
            except LonchiError:
                self.order_id = None
            else:
                if order["status"] == "abierta":
                    return self.order_id
                self.order_id = None
        self.order_id = self.ctx.orders.start_order(
            kind=self.kind,
            table_id=self.table_id,
            customer_name=self.customer_name,
            address=self.address,
            phone=self.phone,
            staff_id=self.ctx.staff.id if self.ctx.staff else None,
        )
        return self.order_id

    def add_product(self, product_id: int, qty: int = 1, notes: str = "") -> None:
        order_id = self._ensure_order()
        self.ctx.orders.add_product(order_id, product_id, qty, notes)
        self.refresh()
        self.changed.emit()

    def refresh(self) -> None:
        order = None
        items: list[dict] = []
        if self.order_id:
            try:
                order = self.ctx.orders.get(self.order_id)
                items = self.ctx.orders.items(self.order_id)
            except LonchiError:
                self.order_id = None
                order = None
        if order and order["status"] != "abierta":
            self.order_id = None
            order = None
        self.items_table.setRowCount(len(items))
        for index, item in enumerate(items):
            name = item["name"]
            if item["notes"]:
                name = f"{name}  ({item['notes']})"
            name_item = QTableWidgetItem(name)
            name_item.setData(Qt.ItemDataRole.UserRole, int(item["id"]))
            qty_item = QTableWidgetItem(str(item["qty"]))
            qty_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            total_item = QTableWidgetItem(fmt(int(item["qty"]) * int(item["unit_price_cents"])))
            total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.items_table.setItem(index, 0, name_item)
            self.items_table.setItem(index, 1, qty_item)
            self.items_table.setItem(index, 2, total_item)
        subtotal = sum(int(item["qty"]) * int(item["unit_price_cents"]) for item in items)
        tip = int(order["tip_cents"]) if order else 0
        if tip:
            self.subtotal_label.setText(f"Subtotal {fmt(subtotal)} · propina {fmt(tip)}")
        else:
            self.subtotal_label.setText(f"Subtotal {fmt(subtotal)}")
        self.total_label.setText(fmt(subtotal + tip))
        if order:
            self.order_badge.setText(f"#{self.order_id}")
            bits = [self._kind_text(order)]
            if order.get("table_name"):
                bits.append(str(order["table_name"]))
            elif order.get("customer_name"):
                bits.append(str(order["customer_name"]))
            self.context_label.setText(" · ".join(bit for bit in bits if bit))
        else:
            self.order_badge.setText("Nueva")
            self.context_label.setText(self._empty_hint())

    def _kind_text(self, order: dict) -> str:
        from lonchi.core.models import ORDER_KINDS

        return ORDER_KINDS.get(order["kind"], order["kind"])

    def _empty_hint(self) -> str:
        from lonchi.core.models import ORDER_KINDS

        return f"{ORDER_KINDS.get(self.kind, 'Cuenta')}: toca un platillo para empezar."

    # --- Acciones ---------------------------------------------------------

    def _item_id(self) -> int | None:
        return selected_id(self.items_table, 0)

    def _minus(self) -> None:
        item_id = self._item_id()
        if item_id is None:
            show_warning(self, "Primero toca el platillo que quieres cambiar.")
            return
        self.ctx.orders.change_qty(item_id, -1)
        self.refresh()
        self.changed.emit()

    def _plus(self) -> None:
        item_id = self._item_id()
        if item_id is None:
            show_warning(self, "Primero toca el platillo que quieres cambiar.")
            return
        self.ctx.orders.change_qty(item_id, 1)
        self.refresh()
        self.changed.emit()

    def _note(self) -> None:
        item_id = self._item_id()
        if item_id is None:
            show_warning(self, "Primero toca el platillo que quieres anotar.")
            return
        current = ""
        for item in self.ctx.orders.items(self.order_id) if self.order_id else []:
            if int(item["id"]) == item_id:
                current = item["notes"]
        text, ok = QInputDialog.getMultiLineText(
            self, "Nota para cocina", "¿Qué necesita este platillo?", current
        )
        if not ok:
            return
        self.ctx.orders.set_note(item_id, text.strip())
        self.refresh()

    def _remove(self) -> None:
        item_id = self._item_id()
        if item_id is None:
            show_warning(self, "Primero toca el platillo que quieres quitar.")
            return
        self.ctx.orders.remove_item(item_id)
        self.refresh()
        self.changed.emit()

    def _add_custom(self) -> None:
        name, ok = QInputDialog.getText(self, "Otro concepto", "¿Qué se está vendiendo?")
        if not ok or not name.strip():
            return
        price, ok = QInputDialog.getDouble(self, "Otro concepto", "¿Cuánto cuesta?", 0, 0, 999999, 2)
        if not ok:
            return
        self.ctx.orders.add_custom_item(self._ensure_order(), name.strip(), 1, int(round(price * 100)))
        self.refresh()

    def _send_kitchen(self) -> None:
        if not self.order_id:
            show_warning(self, "Todavía no hay platillos en la cuenta.")
            return
        pending = self.ctx.orders.pending_items(self.order_id)
        if not pending:
            show_info(self, "Cocina", "No hay platillos nuevos para cocina.")
            return
        data = self.ctx.comanda_bytes(self.order_id, pending)
        path = self.ctx.printer.save(data, f"comanda-{self.order_id}")
        self.ctx.orders.mark_printed([int(item["id"]) for item in pending])
        show_info(self, "Comanda lista", f"Se guardó la comanda para cocina:\n{path}")

    def _clear(self) -> None:
        if not self.order_id:
            return
        items = self.ctx.orders.items(self.order_id)
        if not items:
            return
        from lonchi.ui.widgets import confirm

        if not confirm(self, "¿Quitar todos los platillos de la cuenta?", "Vaciar cuenta"):
            return
        for item in items:
            self.ctx.orders.remove_item(int(item["id"]))
        self.refresh()
        self.changed.emit()

    def _pay(self) -> None:
        if not self.order_id or not self.ctx.orders.items(self.order_id):
            show_warning(self, "Agrega al menos un platillo antes de cobrar.")
            return
        dialog = PaymentDialog(self.ctx, self.order_id, self)
        order_id = self.order_id
        dialog.exec()
        if dialog.paid is None:
            return
        self.order_id = None
        self.refresh()
        self.changed.emit()
        self.paid.emit(order_id)
