"""Gastos del negocio."""

from __future__ import annotations

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.formats import format_datetime
from lonchi.core.money import fmt
from lonchi.ui.dialogs import cents_from_spin, money_spin
from lonchi.ui.widgets import (
    card,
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

CATEGORIES = ["Insumos", "Servicios", "Renta", "Sueldos", "Limpieza", "General"]


class ExpensesPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        layout.addWidget(heading("Gastos", "Apunta las compras del día para saber cuánto te quedó."))

        form_card, form_layout = card(16, 10)
        row = QHBoxLayout()
        self.description = QLineEdit()
        self.description.setPlaceholderText("¿Qué compraste o pagaste? Ejemplo: tortillas")
        self.description.setMinimumHeight(48)
        self.amount = money_spin(big=True)
        self.amount.setMaximumWidth(200)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.category.setMinimumHeight(48)
        add = make_button("＋ Registrar gasto", "primary", height=54)
        connect(add, self, self._add)
        row.addWidget(self.description, 2)
        row.addWidget(self.amount, 1)
        row.addWidget(self.category, 1)
        row.addWidget(add)
        form_layout.addLayout(row)
        layout.addWidget(form_card)

        self.expenses_table = table(["Fecha", "Concepto", "Categoría", "Importe"], stretch_column=1, height=320)
        layout.addWidget(self.expenses_table, 1)
        bottom = QHBoxLayout()
        delete = make_button("Eliminar gasto", "danger", height=46)
        connect(delete, self, self._delete)
        bottom.addWidget(delete)
        bottom.addStretch(1)
        self.total_label = hint("")
        bottom.addWidget(self.total_label)
        layout.addLayout(bottom)
        self.refresh()

    def refresh(self) -> None:
        expenses = self.ctx.expenses.list()
        self.expenses_table.setRowCount(len(expenses))
        for row_index, expense in enumerate(expenses):
            from PySide6.QtWidgets import QTableWidgetItem

            values = [
                format_datetime(expense["created_at"]),
                expense["description"],
                expense["category"],
                fmt(int(expense["amount_cents"])),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(expense["id"]))
                self.expenses_table.setItem(row_index, column, item)
        total = sum(int(expense["amount_cents"]) for expense in expenses)
        self.total_label.setText(f"{len(expenses)} gastos · total {fmt(total)}")

    def _add(self) -> None:
        try:
            self.ctx.expenses.add(
                self.description.text(),
                cents_from_spin(self.amount),
                self.category.currentText(),
                self.ctx.staff.id if self.ctx.staff else None,
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.description.clear()
        self.amount.setValue(0)
        self.refresh()

    def _delete(self) -> None:
        expense_id = selected_id(self.expenses_table)
        if expense_id is None:
            show_warning(self, "Toca el gasto que quieres borrar.")
            return
        if not confirm(self, "¿Borrar este gasto?", "Borrar gasto"):
            return
        self.ctx.expenses.delete(expense_id)
        self.refresh()
