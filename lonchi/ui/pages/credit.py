"""Fiado: clientes, cargos, abonos, saldos e historial."""

from __future__ import annotations

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.formats import format_datetime
from lonchi.core.money import fmt
from lonchi.ui.dialogs import CustomerDialog
from lonchi.ui.widgets import (
    connect,
    fill_table,
    heading,
    hint,
    label,
    make_button,
    selected_id,
    show_error,
    show_warning,
    table,
)


class HistoryDialog(QDialog):
    def __init__(self, ctx, customer: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Historial de {customer['name']}")
        self.setMinimumSize(560, 480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.addWidget(label(f"{customer['name']}", "h1"))
        layout.addWidget(label(f"Debe hoy: {fmt(int(customer['balance_cents']))}", "totalSmall"))
        table_widget = table(["Fecha", "Movimiento", "Nota", "Importe"], height=300)
        entries = ctx.credit.history(int(customer["id"]))
        fill_table(
            table_widget,
            [
                [
                    format_datetime(entry["created_at"]),
                    "Cargo (fiado)" if entry["kind"] == "cargo" else "Abono",
                    entry["note"] or "",
                    fmt(int(entry["amount_cents"])),
                ]
                for entry in entries
            ],
        )
        layout.addWidget(table_widget, 1)
        buttons = QDialogButtonBox()
        close = buttons.addButton("Cerrar", QDialogButtonBox.ButtonRole.RejectRole)
        close.setMinimumHeight(46)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class CreditPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(heading("Fiado", "Apunta lo que deben tus clientes y registra los abonos."), 1)
        new_customer = make_button("＋ Cliente nuevo", "primary", height=52)
        connect(new_customer, self, self._new_customer)
        header.addWidget(new_customer)
        layout.addLayout(header)

        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 Buscar cliente…")
        self.search.setMinimumHeight(48)
        self.search.textChanged.connect(self.refresh)
        layout.addWidget(self.search)

        self.customers_table = table(["Cliente", "Teléfono", "Debe", "Notas"], stretch_column=3, height=320)
        layout.addWidget(self.customers_table, 1)

        buttons = QHBoxLayout()
        charge = make_button("＋ Apuntar fiado", "primary", height=50)
        connect(charge, self, self._charge)
        payment = make_button("💵 Registrar abono", "success", height=50)
        connect(payment, self, self._payment)
        history = make_button("📜 Historial", height=50)
        connect(history, self, self._history)
        edit = make_button("✏ Editar", height=50)
        connect(edit, self, self._edit)
        for button in (charge, payment, history, edit):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.total_label = hint("")
        layout.addWidget(self.total_label)
        self.refresh()

    def _selected_customer(self) -> dict | None:
        customer_id = selected_id(self.customers_table)
        if customer_id is None:
            show_warning(self, "Toca el cliente.")
            return None
        try:
            return self.ctx.credit.get(customer_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return None

    def refresh(self) -> None:
        customers = self.ctx.credit.list_customers(self.search.text().strip())
        self.customers_table.setRowCount(len(customers))
        for row_index, customer in enumerate(customers):
            from PySide6.QtWidgets import QTableWidgetItem

            values = [
                customer["name"],
                customer["phone"] or "",
                fmt(int(customer["balance_cents"])),
                customer["notes"] or "",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(customer["id"]))
                self.customers_table.setItem(row_index, column, item)
        debtors = [customer for customer in customers if int(customer["balance_cents"]) > 0]
        total = sum(int(customer["balance_cents"]) for customer in debtors)
        self.total_label.setText(
            f"{len(debtors)} clientes deben {fmt(total)}" if debtors else "Nadie debe fiado."
        )

    def _new_customer(self) -> None:
        dialog = CustomerDialog(self.ctx, self)
        if dialog.exec():
            self.refresh()

    def _edit(self) -> None:
        customer = self._selected_customer()
        if not customer:
            return
        dialog = CustomerDialog(self.ctx, self, customer)
        if dialog.exec():
            self.refresh()

    def _charge(self) -> None:
        customer = self._selected_customer()
        if not customer:
            return
        amount, ok = QInputDialog.getDouble(
            self, "Apuntar fiado", f"¿Cuánto se fió {customer['name']}?", 0, 0, 999999, 2
        )
        if not ok or amount <= 0:
            return
        note, ok = QInputDialog.getText(self, "Apuntar fiado", "Nota (opcional)")
        if not ok:
            return
        try:
            self.ctx.credit.add_charge(int(customer["id"]), int(round(amount * 100)), note)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def _payment(self) -> None:
        customer = self._selected_customer()
        if not customer:
            return
        balance = int(customer["balance_cents"])
        if balance <= 0:
            show_warning(self, "Ese cliente no debe nada.")
            return
        amount, ok = QInputDialog.getDouble(
            self, "Registrar abono", f"{customer['name']} debe {fmt(balance)}. ¿Cuánto abona?", 0, 0, 999999, 2
        )
        if not ok or amount <= 0:
            return
        note, ok = QInputDialog.getText(self, "Registrar abono", "Nota (opcional)")
        if not ok:
            return
        try:
            self.ctx.credit.add_payment(int(customer["id"]), int(round(amount * 100)), note)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def _history(self) -> None:
        customer = self._selected_customer()
        if not customer:
            return
        HistoryDialog(self.ctx, customer, self).exec()
