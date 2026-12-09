"""Caja: apertura, entradas, salidas y corte."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.formats import format_datetime, format_time
from lonchi.core.money import fmt
from lonchi.services.cash import CutResult
from lonchi.ui.dialogs import cents_from_spin, money_spin
from lonchi.ui.widgets import (
    card,
    connect,
    fill_table,
    heading,
    hint,
    label,
    make_button,
    section_title,
    show_error,
    show_info,
    show_warning,
    table,
)


class CutDialog(QDialog):
    def __init__(self, ctx, session_id: int, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.session_id = session_id
        self.result: CutResult | None = None
        self.data = ctx.cash.breakdown(session_id)
        self.setWindowTitle("Corte de caja")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)
        layout.addWidget(label("Corte de caja", "h1"))
        layout.addWidget(hint("Cuenta el dinero que hay en la caja y escríbelo. LONCHI te dice si falta o sobra."))
        rows = [
            ("Fondo inicial", self.data["opening_cents"]),
            ("Ventas en efectivo", self.data["cash_sales_cents"]),
            ("Propinas en efectivo", self.data["cash_tips_cents"]),
            ("Entradas de dinero", self.data["entries_cents"]),
            ("Salidas de dinero", -self.data["withdrawals_cents"]),
        ]
        grid = QFormLayout()
        for text, value in rows:
            grid.addRow(text, label(fmt(int(value))))
        grid.addRow("DEBERÍA HABER", label(fmt(int(self.data["expected_cents"])), "totalSmall"))
        layout.addLayout(grid)
        form = QFormLayout()
        self.counted = money_spin(int(self.data["expected_cents"]), big=True)
        self.counted.valueChanged.connect(self._update_difference)
        self.note_input = QLineEdit()
        self.note_input.setPlaceholderText("Nota del corte (opcional)")
        form.addRow("Conté en caja", self.counted)
        form.addRow("Nota", self.note_input)
        layout.addLayout(form)
        self.difference = label("", "moneyGood")
        layout.addWidget(self.difference)
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        accept = buttons.addButton("Terminar corte", QDialogButtonBox.ButtonRole.AcceptRole)
        accept.setObjectName("success")
        accept.setMinimumHeight(56)
        cancel.setMinimumHeight(56)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._close)
        layout.addWidget(buttons)
        self._update_difference()

    def _update_difference(self) -> None:
        difference = cents_from_spin(self.counted) - int(self.data["expected_cents"])
        if difference == 0:
            self.difference.setText("La caja cuadra perfecto.")
            self.difference.setObjectName("moneyGood")
        elif difference > 0:
            self.difference.setText(f"Sobran {fmt(difference)}")
            self.difference.setObjectName("moneyGood")
        else:
            self.difference.setText(f"Faltan {fmt(-difference)}")
            self.difference.setObjectName("moneyBad")
        self.difference.setStyleSheet("")

    def _close(self) -> None:
        try:
            self.result = self.ctx.cash.close_session(
                cents_from_spin(self.counted), note=self.note_input.text()
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class CashPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        layout.addWidget(heading("Caja", "Abre la caja al empezar el día. Haz el corte al cerrar."))
        status_card, status_layout = card(18, 8)
        head = QHBoxLayout()
        self.status_title = label("", "h2")
        head.addWidget(self.status_title)
        head.addStretch(1)
        self.status_badge = label("", "badge")
        head.addWidget(self.status_badge)
        status_layout.addLayout(head)
        self.status_detail = label("", "hint", wrap=True)
        status_layout.addWidget(self.status_detail)
        self.expected_label = label(fmt(0), "totalSmall")
        status_layout.addWidget(self.expected_label)
        buttons = QHBoxLayout()
        self.open_button = make_button("🔓 Abrir caja", "primary", height=54)
        connect(self.open_button, self, self._open)
        self.entry_button = make_button("＋ Entrada de dinero", height=54)
        connect(self.entry_button, self, lambda: self._movement("entrada"))
        self.exit_button = make_button("− Salida de dinero", height=54)
        connect(self.exit_button, self, lambda: self._movement("salida"))
        self.cut_button = make_button("🧾 Hacer corte", "success", height=54)
        connect(self.cut_button, self, self._cut)
        for button in (self.open_button, self.entry_button, self.exit_button, self.cut_button):
            buttons.addWidget(button)
        status_layout.addLayout(buttons)
        layout.addWidget(status_card)

        layout.addWidget(section_title("Movimientos de esta caja"))
        self.movements_table = table(["Hora", "Tipo", "Motivo", "Importe"], height=180)
        layout.addWidget(self.movements_table, 1)

        layout.addWidget(section_title("Cortes anteriores"))
        self.history_table = table(["Apertura", "Cierre", "Esperado", "Contado", "Diferencia"], height=180)
        layout.addWidget(self.history_table, 1)
        self.refresh()

    def _session_id(self) -> int | None:
        session = self.ctx.cash.current_session()
        return int(session["id"]) if session else None

    def refresh(self) -> None:
        session = self.ctx.cash.current_session()
        if session:
            self.status_title.setText(f"Caja abierta desde las {format_time(session['opened_at'])}")
            self.status_badge.setText("ABIERTA")
            self.status_badge.setObjectName("badgeGreen")
            data = self.ctx.cash.breakdown(int(session["id"]))
            self.status_detail.setText(
                f"Fondo inicial {fmt(int(data['opening_cents']))} · {data['tickets']} tickets · "
                f"ventas en efectivo {fmt(int(data['cash_sales_cents']))} · propinas {fmt(int(data['cash_tips_cents']))}"
            )
            self.expected_label.setText(f"Debería haber en caja: {fmt(int(data['expected_cents']))}")
            movements = self.ctx.cash.movements(int(session["id"]))
            fill_table(
                self.movements_table,
                [
                    [format_time(m["created_at"]), m["kind"].title(), m["reason"], fmt(int(m["amount_cents"]))]
                    for m in reversed(movements)
                ],
            )
        else:
            self.status_title.setText("La caja está cerrada")
            self.status_badge.setText("CERRADA")
            self.status_badge.setObjectName("badgeRed")
            self.status_detail.setText("Abre la caja para recibir efectivo y hacer el corte al final del día.")
            self.expected_label.setText("Debería haber en caja: —")
            self.movements_table.setRowCount(0)
        self.status_badge.setStyleSheet("")
        self.open_button.setEnabled(session is None)
        self.entry_button.setEnabled(session is not None)
        self.exit_button.setEnabled(session is not None)
        self.cut_button.setEnabled(session is not None)
        history = self.ctx.cash.history(15)
        fill_table(
            self.history_table,
            [
                [
                    format_datetime(row["opened_at"]),
                    format_datetime(row["closed_at"]),
                    fmt(int(row["expected_cents"] or 0)),
                    fmt(int(row["counted_cents"] or 0)),
                    fmt(int(row["difference_cents"] or 0)),
                ]
                for row in history
            ],
        )

    def _open(self) -> None:
        amount, ok = QInputDialog.getDouble(self, "Abrir caja", "¿Con cuánto dinero empiezas la caja?", 0, 0, 999999, 2)
        if not ok:
            return
        try:
            self.ctx.cash.open_session(int(round(amount * 100)), self.ctx.staff.id if self.ctx.staff else None)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()
        show_info(self, "Caja abierta", "Ya puedes cobrar en efectivo.")

    def _movement(self, kind: str) -> None:
        title = "Entrada de dinero" if kind == "entrada" else "Salida de dinero"
        amount, ok = QInputDialog.getDouble(self, title, "¿Cuánto dinero?", 0, 0, 999999, 2)
        if not ok:
            return
        reason, ok = QInputDialog.getText(self, title, "¿Para qué fue?")
        if not ok:
            return
        try:
            self.ctx.cash.add_movement(kind, int(round(amount * 100)), reason)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def _cut(self) -> None:
        session_id = self._session_id()
        if session_id is None:
            show_warning(self, "No hay caja abierta.")
            return
        dialog = CutDialog(self.ctx, session_id, self)
        if dialog.exec() and dialog.result:
            self.refresh()
            result = dialog.result
            text = f"Esperado: {fmt(result.expected_cents)}\nContado: {fmt(result.counted_cents)}"
            if result.difference_cents == 0:
                text += "\n\nLa caja cuadra perfecto."
            elif result.difference_cents > 0:
                text += f"\n\nSobran {fmt(result.difference_cents)}."
            else:
                text += f"\n\nFaltan {fmt(-result.difference_cents)}."
            show_info(self, "Corte terminado", text)
