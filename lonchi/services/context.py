"""Contexto de la aplicación: une rutas, base de datos y servicios."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from lonchi import __version__
from lonchi.core.config import AppPaths, build_paths
from lonchi.core.formats import format_time
from lonchi.core.logging_setup import get_logger, setup_logging
from lonchi.core.models import BusinessInfo, Staff
from lonchi.data.db import Database
from lonchi.data.migrations import current_version, migrate
from lonchi.data.repos import PaymentRepo, SettingsRepo
from lonchi.services.auth import AuthService
from lonchi.services.backup import BackupService
from lonchi.services.cash import CashService
from lonchi.services.catalog import CatalogService
from lonchi.services.credit import CreditService
from lonchi.services.expenses import ExpenseService
from lonchi.services.inventory import InventoryService
from lonchi.services.license import MasterAccess, RememberedLogin
from lonchi.services.orders import OrderService
from lonchi.services.payments import PaymentService
from lonchi.services.printing import TicketPrinter, build_comanda, build_ticket
from lonchi.services.reports import ReportService


@dataclass
class AppContext:
    paths: AppPaths
    db: Database
    logger: logging.Logger
    settings: SettingsRepo
    auth: AuthService
    catalog: CatalogService
    orders: OrderService
    payments: PaymentService
    cash: CashService
    credit: CreditService
    inventory: InventoryService
    expenses: ExpenseService
    reports: ReportService
    backups: BackupService
    printer: TicketPrinter
    master: MasterAccess
    staff: Staff | None = None
    version: str = __version__
    session_notes: list[str] = field(default_factory=list)

    # --- Negocio ----------------------------------------------------------

    def business_info(self) -> BusinessInfo:
        width = int(self.settings.get("printer_width_mm", "80") or "80")
        return BusinessInfo(
            name=self.settings.get("business_name", "Mi lonchería") or "Mi lonchería",
            address=self.settings.get("business_address", ""),
            phone=self.settings.get("business_phone", ""),
            footer=self.settings.get("ticket_footer", "¡Gracias por su visita!"),
            printer_width_mm=58 if width <= 58 else 80,
        )

    def save_business(
        self, name: str, address: str, phone: str, footer: str, width_mm: int, logo_path: str | None = None
    ) -> None:
        self.settings.set("business_name", name.strip() or "Mi lonchería")
        self.settings.set("business_address", address.strip())
        self.settings.set("business_phone", phone.strip())
        self.settings.set("ticket_footer", footer.strip())
        self.settings.set("printer_width_mm", "58" if width_mm <= 58 else "80")
        if logo_path is not None:
            self.settings.set("business_logo", str(logo_path))

    def logo_path(self) -> str:
        path = self.settings.get("business_logo", "").strip()
        if path and Path(path).exists():
            return path
        return ""

    # --- Impresora --------------------------------------------------------

    def printer_name(self) -> str:
        return self.settings.get("printer_name", "").strip()

    def print_target(self) -> str | None:
        """Saved printer when it exists, else the Windows default printer."""
        saved = self.printer_name()
        printers = self.printer.printers()
        if saved and (not printers or saved in printers):
            return saved
        default = self.printer.default_printer()
        if default:
            return default
        return printers[0] if printers else None

    def staff_id(self) -> int | None:
        """Id del empleado que entró. El usuario maestro no está en la tabla."""
        if self.staff is None or int(self.staff.id) <= 0:
            return None
        return int(self.staff.id)

    def remember(self) -> RememberedLogin:
        return RememberedLogin(self.paths.data / "sesion.json")

    # --- Permisos ---------------------------------------------------------

    def can(self, permission: str) -> bool:
        return AuthService.can(self.staff, permission)

    def require(self, permission: str) -> None:
        AuthService.require(self.staff, permission)

    # --- Tickets ----------------------------------------------------------

    def ticket_payload(self, order_id: int) -> dict:
        order = self.orders.get(order_id)
        items = self.orders.items(order_id)
        payments = [dict(row) for row in PaymentRepo(self.db).for_order(order_id)]
        subtotal = sum(int(item["qty"]) * int(item["unit_price_cents"]) for item in items)
        return {
            "order": order,
            "items": items,
            "payments": payments,
            "subtotal_cents": subtotal,
            "tip_cents": int(order["tip_cents"]),
            "total_cents": subtotal + int(order["tip_cents"]),
            "change_cents": sum(int(row["change_cents"]) for row in payments),
        }

    def ticket_bytes(self, order_id: int) -> bytes:
        payload = self.ticket_payload(order_id)
        return build_ticket(
            self.business_info(),
            payload["order"],
            payload["items"],
            payload["payments"],
            payload["subtotal_cents"],
            payload["tip_cents"],
            payload["total_cents"],
            payload["change_cents"],
        )

    def comanda_bytes(self, order_id: int, items: list[dict] | None = None) -> bytes:
        order = self.orders.get(order_id)
        rows = items if items is not None else self.orders.pending_items(order_id)
        return build_comanda(self.business_info(), order, rows)

    # --- Estado -----------------------------------------------------------

    def cash_status_text(self) -> str:
        session = self.cash.current_session()
        if not session:
            return "Caja cerrada"
        return f"Caja abierta desde {format_time(session['opened_at'])}"

    def employee_text(self) -> str:
        if self.staff is None:
            return "Sin empleado registrado"
        return f"{self.staff.name} · {self.staff.role.title()}"

    def schema_version(self) -> int:
        return current_version(self.db)


def build_context(root: Path | str | None = None, auto_backup: bool = True) -> AppContext:
    paths = build_paths(root)
    logger = setup_logging(paths.logs)
    db = Database(paths.db_file)
    migrate(db)
    logger.info("LONCHI %s iniciando con base %s", __version__, paths.db_file)

    settings = SettingsRepo(db)
    context = AppContext(
        paths=paths,
        db=db,
        logger=logger,
        settings=settings,
        auth=AuthService(db),
        catalog=CatalogService(db),
        orders=OrderService(db),
        payments=PaymentService(db),
        cash=CashService(db),
        credit=CreditService(db),
        inventory=InventoryService(db),
        expenses=ExpenseService(db),
        reports=ReportService(db),
        backups=BackupService(db, paths.backups),
        printer=TicketPrinter(paths.tickets),
        master=MasterAccess(paths.data / ".acceso.json"),
    )
    if auto_backup:
        try:
            context.backups.auto_backup_if_needed()
        except Exception:  # noqa: BLE001 - a backup problem must not block sales
            get_logger("startup").warning("No se pudo hacer el respaldo automático", exc_info=True)
    return context
