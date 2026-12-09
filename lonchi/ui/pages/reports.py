"""Reportes y exportación a PDF y Excel."""

from __future__ import annotations

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.money import fmt
from lonchi.core.models import PAYMENT_METHODS
from lonchi.services.export import write_pdf, write_xlsx
from lonchi.ui.widgets import (
    card,
    connect,
    fill_table,
    heading,
    hint,
    label,
    make_button,
    show_error,
    show_info,
    table,
)


class ReportPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.report = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(10)
        layout.addWidget(heading("Reportes", "Lo que vendiste, lo que gastaste y lo que te quedó."))

        bar = QHBoxLayout()
        self.start = QDateEdit(QDate.currentDate())
        self.start.setCalendarPopup(True)
        self.start.setDisplayFormat("dd/MM/yyyy")
        self.start.setMinimumHeight(46)
        self.end = QDateEdit(QDate.currentDate())
        self.end.setCalendarPopup(True)
        self.end.setDisplayFormat("dd/MM/yyyy")
        self.end.setMinimumHeight(46)
        bar.addWidget(label("Desde"))
        bar.addWidget(self.start)
        bar.addWidget(label("Hasta"))
        bar.addWidget(self.end)
        today = make_button("Hoy", height=46)
        connect(today, self, lambda: self._preset(0))
        week = make_button("Últimos 7 días", height=46)
        connect(week, self, lambda: self._preset(6))
        month = make_button("Este mes", height=46)
        connect(month, self, lambda: self._preset(30))
        view = make_button("🔄 Ver reporte", "primary", height=46)
        connect(view, self, self.refresh)
        pdf = make_button("📄 Exportar PDF", height=46)
        connect(pdf, self, self._export_pdf)
        excel = make_button("📊 Exportar Excel", height=46)
        connect(excel, self, self._export_xlsx)
        for widget in (today, week, month, view, pdf, excel):
            bar.addWidget(widget)
        bar.addStretch(1)
        layout.addLayout(bar)

        cards = QHBoxLayout()
        self.sales_label = self._metric(cards, "Ventas cobradas")
        self.tips_label = self._metric(cards, "Propinas")
        self.expenses_label = self._metric(cards, "Gastos")
        self.net_label = self._metric(cards, "Te quedó")
        layout.addLayout(cards)
        self.detail_label = hint("")
        layout.addWidget(self.detail_label)

        tables = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(label("Cómo pagaron", "h2"))
        self.methods_table = table(["Forma de pago", "Tickets", "Importe"], height=190)
        left.addWidget(self.methods_table)
        left.addWidget(label("Platillos más vendidos", "h2"))
        self.top_table = table(["Platillo", "Cantidad", "Importe"], height=190)
        left.addWidget(self.top_table)
        tables.addLayout(left, 1)
        right = QVBoxLayout()
        right.addWidget(label("Día por día", "h2"))
        self.days_table = table(["Día", "Tickets", "Ventas"], height=190)
        right.addWidget(self.days_table)
        right.addWidget(label("Fiado pendiente", "h2"))
        self.credit_label = label("", "h2")
        right.addWidget(self.credit_label)
        right.addWidget(hint("El fiado no entra como dinero cobrado hasta que el cliente abona."))
        right.addStretch(1)
        tables.addLayout(right, 1)
        layout.addLayout(tables, 1)
        self.refresh()

    def _metric(self, layout, title: str):
        frame, box = card(14, 4)
        box.addWidget(label(title, "hint"))
        value = label(fmt(0), "totalSmall")
        box.addWidget(value)
        layout.addWidget(frame)
        return value

    def _preset(self, days: int) -> None:
        today = QDate.currentDate()
        self.start.setDate(today.addDays(-days))
        self.end.setDate(today)
        self.refresh()

    def refresh(self) -> None:
        start = self.start.date().toString("yyyy-MM-dd")
        end = self.end.date().toString("yyyy-MM-dd")
        if start > end:
            show_error(self, "La fecha «Desde» no puede ser mayor que «Hasta».")
            return
        try:
            self.report = self.ctx.reports.range(start, end)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        report = self.report
        self.sales_label.setText(fmt(report.paid_cents))
        self.tips_label.setText(fmt(report.tips_cents))
        self.expenses_label.setText(fmt(report.expenses_cents))
        self.net_label.setText(fmt(report.net_cents))
        self.detail_label.setText(
            f"{report.tickets} tickets · promedio por ticket {fmt(report.average_ticket_cents)} · "
            f"subtotal {fmt(report.subtotal_cents)}"
        )
        fill_table(
            self.methods_table,
            [
                [
                    PAYMENT_METHODS.get(row["method"], row["method"]),
                    row["tickets"],
                    fmt(int(row["amount_cents"])),
                ]
                for row in report.by_method
            ],
        )
        fill_table(
            self.top_table,
            [[row["name"], int(row["qty"]), fmt(int(row["total_cents"]))] for row in report.top_products],
        )
        fill_table(
            self.days_table,
            [[row["day"], row["tickets"], fmt(int(row["subtotal_cents"]))] for row in report.by_day],
        )
        self.credit_label.setText(fmt(report.credit_total_cents))

    def _export_pdf(self) -> None:
        if not self.report:
            return
        report = self.report
        default = str(self.ctx.paths.exports / f"reporte-{report.start}-a-{report.end}.pdf")
        path, _ = QFileDialog.getSaveFileName(self, "Guardar PDF", default, "PDF (*.pdf)")
        if not path:
            return
        sections = [
            (
                "Resumen",
                [
                    ["Tickets cobrados", str(report.tickets)],
                    ["Ventas cobradas", fmt(report.paid_cents)],
                    ["Propinas", fmt(report.tips_cents)],
                    ["Gastos", fmt(report.expenses_cents)],
                    ["Te quedó", fmt(report.net_cents)],
                    ["Fiado pendiente", fmt(report.credit_total_cents)],
                ],
            ),
            (
                "Cómo pagaron",
                [[PAYMENT_METHODS.get(row["method"], row["method"]), fmt(int(row["amount_cents"]))] for row in report.by_method]
                or [["Sin ventas", ""]],
            ),
            (
                "Platillos más vendidos",
                [[row["name"], f"{int(row['qty'])} · {fmt(int(row['total_cents']))}"] for row in report.top_products]
                or [["Sin ventas", ""]],
            ),
        ]
        try:
            saved = write_pdf(path, "Reporte de ventas", f"Del {report.start} al {report.end}", sections, self.ctx.business_info().name)
        except Exception as exc:  # noqa: BLE001
            show_error(self, f"No se pudo crear el PDF. {exc}")
            return
        show_info(self, "PDF listo", f"Se guardó el reporte en:\n{saved}")

    def _export_xlsx(self) -> None:
        if not self.report:
            return
        report = self.report
        default = str(self.ctx.paths.exports / f"reporte-{report.start}-a-{report.end}.xlsx")
        path, _ = QFileDialog.getSaveFileName(self, "Guardar Excel", default, "Excel (*.xlsx)")
        if not path:
            return
        sheets = {
            "Resumen": [
                ["Concepto", "Valor"],
                ["Desde", report.start],
                ["Hasta", report.end],
                ["Tickets cobrados", report.tickets],
                ["Ventas cobradas", report.paid_cents / 100],
                ["Propinas", report.tips_cents / 100],
                ["Gastos", report.expenses_cents / 100],
                ["Te quedó", report.net_cents / 100],
                ["Fiado pendiente", report.credit_total_cents / 100],
            ],
            "Formas de pago": [["Forma de pago", "Tickets", "Importe"]]
            + [
                [PAYMENT_METHODS.get(row["method"], row["method"]), row["tickets"], row["amount_cents"] / 100]
                for row in report.by_method
            ],
            "Platillos": [["Platillo", "Cantidad", "Importe"]]
            + [[row["name"], int(row["qty"]), row["total_cents"] / 100] for row in report.top_products],
            "Días": [["Día", "Tickets", "Ventas"]]
            + [[row["day"], row["tickets"], row["subtotal_cents"] / 100] for row in report.by_day],
        }
        try:
            saved = write_xlsx(path, sheets)
        except Exception as exc:  # noqa: BLE001
            show_error(self, f"No se pudo crear el Excel. {exc}")
            return
        show_info(self, "Excel listo", f"Se guardó el reporte en:\n{saved}")
