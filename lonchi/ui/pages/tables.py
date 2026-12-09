"""Mesas y cuentas: abrir, mover, unir y dividir."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.money import fmt
from lonchi.ui.account import AccountPanel
from lonchi.ui.widgets import (
    confirm,
    connect,
    heading,
    hint,
    make_button,
    show_error,
    show_info,
    show_warning,
)


class SplitDialog(QDialog):
    def __init__(self, ctx, order_id: int, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.order_id = order_id
        self.item_ids: list[int] = []
        self.setWindowTitle("Dividir la cuenta")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(QLabel("Elige los platillos que se van a separar a otra cuenta:"))
        self.list = QListWidget()
        self.list.setMinimumHeight(260)
        for item in ctx.orders.items(order_id):
            entry = QListWidgetItem(
                f"{item['qty']} x {item['name']}  —  {fmt(int(item['qty']) * int(item['unit_price_cents']))}"
            )
            entry.setData(Qt.ItemDataRole.UserRole, int(item["id"]))
            entry.setFlags(entry.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            entry.setCheckState(Qt.CheckState.Unchecked)
            self.list.addItem(entry)
        layout.addWidget(self.list)
        layout.addWidget(hint("Deja al menos un platillo en la cuenta original."))
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        accept = buttons.addButton("Separar cuenta", QDialogButtonBox.ButtonRole.AcceptRole)
        accept.setObjectName("primary")
        accept.setMinimumHeight(50)
        cancel.setMinimumHeight(50)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._accept)
        layout.addWidget(buttons)

    def _accept(self) -> None:
        ids = [
            self.list.item(index).data(Qt.ItemDataRole.UserRole)
            for index in range(self.list.count())
            if self.list.item(index).checkState() == Qt.CheckState.Checked
        ]
        if not ids:
            show_warning(self, "Selecciona al menos un platillo.")
            return
        self.item_ids = ids
        self.accept()


class AccountDialog(QDialog):
    def __init__(self, ctx, kind: str, table_id: int | None = None, order_id: int | None = None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.table_id = table_id
        self.order_id = order_id
        title = "Cuenta"
        if table_id:
            try:
                title = ctx.orders.get(order_id)["table_name"] if order_id else ""
            except Exception:  # noqa: BLE001
                title = ""
        self.setWindowTitle(f"Cuenta {title}".strip())
        self.setMinimumSize(560, 760)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        self.panel = AccountPanel(ctx, kind=kind, table_id=table_id, order_id=order_id)
        self.panel.paid.connect(lambda *_: self.accept())
        layout.addWidget(self.panel, 1)
        self.status = hint("")
        layout.addWidget(self.status)
        controls = QHBoxLayout()
        if table_id:
            move = make_button("↔ Mover mesa", height=46)
            connect(move, self, self._move)
            join = make_button("➕ Unir cuentas", height=46)
            connect(join, self, self._join)
            controls.addWidget(move)
            controls.addWidget(join)
        split = make_button("✂ Dividir cuenta", height=46)
        connect(split, self, self._split)
        controls.addWidget(split)
        layout.addLayout(controls)
        close = make_button("Cerrar", "ghost", height=40)
        close.clicked.connect(self.accept)
        layout.addWidget(close)

    def _move(self) -> None:
        if not self.panel.order_id:
            show_warning(self, "Abre la cuenta con un platillo antes de moverla.")
            return
        tables = [table for table in self.ctx.orders.list_tables() if int(table["id"]) != int(self.table_id or 0)]
        if not tables:
            show_warning(self, "No hay otra mesa disponible.")
            return
        names = [f"{table['name']} ({table['status']})" for table in tables]
        choice, ok = QInputDialog.getItem(self, "Mover mesa", "¿A qué mesa?", names, 0, False)
        if not ok:
            return
        table_id = int(tables[names.index(choice)]["id"])
        try:
            self.ctx.orders.move_order(self.panel.order_id, table_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.table_id = table_id
        self.panel.table_id = table_id
        self.panel.refresh()
        self.status.setText("Mesa cambiada. La mesa anterior quedó libre.")
        show_info(self, "Mesa movida", "La cuenta ya está en la nueva mesa.")

    def _join(self) -> None:
        if not self.panel.order_id:
            show_warning(self, "Todavía no hay platillos para unir.")
            return
        options = [
            order
            for order in self.ctx.orders.open_orders()
            if int(order["id"]) != int(self.panel.order_id)
        ]
        if not options:
            show_warning(self, "No hay otra cuenta abierta para unir.")
            return
        names = [
            f"#{order['id']} · {order['table_name'] or order['kind']} · {fmt(int(order['subtotal_cents']))}"
            for order in options
        ]
        choice, ok = QInputDialog.getItem(self, "Unir cuentas", "¿Con qué cuenta se une?", names, 0, False)
        if not ok:
            return
        target_id = int(options[names.index(choice)]["id"])
        if not confirm(self, f"Los platillos se pasan a la cuenta #{target_id} y esta cuenta se cierra.", "Unir cuentas"):
            return
        try:
            self.ctx.orders.merge_orders(self.panel.order_id, target_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.panel.set_order(target_id)
        self.order_id = target_id
        self.status.setText(f"Cuentas unidas en la cuenta #{target_id}.")
        show_info(self, "Cuentas unidas", f"Todo quedó en la cuenta #{target_id}.")

    def _split(self) -> None:
        if not self.panel.order_id:
            show_warning(self, "Todavía no hay platillos para dividir.")
            return
        dialog = SplitDialog(self.ctx, self.panel.order_id, self)
        if not dialog.exec():
            return
        try:
            new_id = self.ctx.orders.split_items(self.panel.order_id, dialog.item_ids)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.panel.refresh()
        self.status.setText(f"Se separó la cuenta #{new_id}.")
        show_info(self, "Cuenta dividida", f"Los platillos elegidos están ahora en la cuenta #{new_id}.")


class TablesPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(heading("Mesas y cuentas", "Toca una mesa para abrir la cuenta, cobrar o moverla."))
        header.addStretch(1)
        add = make_button("＋ Nueva mesa", height=50)
        connect(add, self, self._add_table)
        header.addWidget(add)
        layout.addLayout(header)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(12)
        layout.addWidget(self.grid_host, 1)
        self.summary = hint("")
        layout.addWidget(self.summary)

    def _add_table(self) -> None:
        name, ok = QInputDialog.getText(self, "Mesa nueva", "Nombre de la mesa", text=f"Mesa {len(self.ctx.orders.list_tables()) + 1}")
        if not ok or not name.strip():
            return
        try:
            self.ctx.orders.create_table(name)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def refresh(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        tables = self.ctx.orders.list_tables()
        occupied = 0
        for index, table in enumerate(tables):
            total = int(table["total_cents"] or 0)
            if table["order_id"]:
                occupied += 1
                state = "Por cobrar" if total > 0 else "Abierta"
                text = f"{table['name']}\n{state} · {fmt(total)}"
                kind = "tableBusy" if table["status"] != "por_cobrar" else "tablePay"
            else:
                text = f"{table['name']}\nLibre"
                kind = "tableFree"
            button = make_button(text, height=104)
            button.setObjectName(kind)
            connect(button, self, lambda t=table: self._open(t))
            self.grid.addWidget(button, index // 4, index % 4)
        self.grid.setRowStretch(self.grid.rowCount(), 1)
        self.summary.setText(f"{len(tables)} mesas · {occupied} con cuenta abierta · {len(tables) - occupied} libres")

    def _open(self, table: dict) -> None:
        try:
            order_id = self.ctx.orders.open_order_for_table(int(table["id"]))
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        dialog = AccountDialog(self.ctx, "mesa", int(table["id"]), order_id, self)
        dialog.exec()
        self.refresh()
