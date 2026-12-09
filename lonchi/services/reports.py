"""Reportes del día, por rango y exportación."""

from __future__ import annotations

from dataclasses import dataclass, field

from lonchi.core.models import today_iso
from lonchi.data.repos import ExpenseRepo, PaymentRepo, ReportRepo


@dataclass
class DayReport:
    start: str
    end: str
    tickets: int = 0
    subtotal_cents: int = 0
    tips_cents: int = 0
    paid_cents: int = 0
    expenses_cents: int = 0
    credit_total_cents: int = 0
    by_method: list[dict] = field(default_factory=list)
    top_products: list[dict] = field(default_factory=list)
    by_day: list[dict] = field(default_factory=list)

    @property
    def net_cents(self) -> int:
        return self.paid_cents - self.expenses_cents

    @property
    def average_ticket_cents(self) -> int:
        return round(self.paid_cents / self.tickets) if self.tickets else 0


class ReportService:
    def __init__(self, db):
        self.db = db
        self.reports = ReportRepo(db)
        self.payments = PaymentRepo(db)
        self.expenses = ExpenseRepo(db)

    def day(self, day: str | None = None) -> DayReport:
        day = day or today_iso()
        return self.range(day, day)

    def range(self, start: str, end: str) -> DayReport:
        summary = self.reports.sales_summary(start, end)
        report = DayReport(
            start=start,
            end=end,
            tickets=int(summary["tickets"]),
            subtotal_cents=int(summary["subtotal_cents"]),
            tips_cents=int(summary["tips_cents"]),
            paid_cents=int(summary["paid_cents"]),
            expenses_cents=self.expenses.total(start, end),
            credit_total_cents=int(self.reports.credit_summary()["total_cents"]),
            by_method=[dict(row) for row in self.payments.totals_by_method(start, end)],
            top_products=[dict(row) for row in self.reports.top_products(start, end)],
            by_day=[dict(row) for row in self.reports.sales_by_day(start, end)],
        )
        return report

    def top_products(self, start: str, end: str, limit: int = 10) -> list[dict]:
        return [dict(row) for row in self.reports.top_products(start, end, limit)]

    def credit_summary(self) -> dict:
        return self.reports.credit_summary()
