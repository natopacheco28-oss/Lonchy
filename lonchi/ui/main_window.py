"""Ventana principal con navegación grande y clara."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.models import ROLE_LABELS
from lonchi.ui.dialogs import LoginDialog
from lonchi.ui.pages.admin import BackupPage, HelpPage, StaffPage
from lonchi.ui.pages.cash import CashPage
from lonchi.ui.pages.credit import CreditPage
from lonchi.ui.pages.expenses import ExpensesPage
from lonchi.ui.pages.inventory import InventoryPage
from lonchi.ui.pages.kitchen import KitchenPage
from lonchi.ui.pages.menu import MenuPage
from lonchi.ui.pages.orders import OrdersPage
from lonchi.ui.pages.reports import ReportPage
from lonchi.ui.pages.sale import SalePage
from lonchi.ui.pages.tables import TablesPage
from lonchi.ui.widgets import label, make_button, show_error

# key: (texto, permiso, clase, es principal)
PAGES = {
    "sale": ("🧾 Vender", "pos", SalePage, True),
    "tables": ("🍽 Mesas", "tables", TablesPage, True),
    "kitchen": ("👨‍🍳 Cocina", "kitchen", KitchenPage, True),
    "cash": ("💵 Caja", "cash", CashPage, True),
    "orders": ("🥡 Pedidos", "orders", OrdersPage, False),
    "menu": ("🥘 Platillos y menú", "menu", MenuPage, False),
    "credit": ("🤝 Fiado", "credit", CreditPage, False),
    "inventory": ("📦 Inventario", "inventory", InventoryPage, False),
    "expenses": ("🛍 Gastos", "expenses", ExpensesPage, False),
    "reports": ("📊 Reportes", "reports", ReportPage, False),
    "staff": ("👥 Empleados y ajustes", "staff", StaffPage, False),
    "backups": ("💾 Respaldos", "backups", BackupPage, False),
    "help": ("❔ Ayuda", None, HelpPage, False),
}


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.pages: dict[str, QWidget] = {}
        self.nav_buttons: dict[str, QPushButton] = {}
        self.setWindowTitle("LONCHI — Tu lonchería, más fácil")
        self.setMinimumSize(1180, 760)
        self._build()
        self._apply_permissions()
        self._start_page()
        self.timer = QTimer(self)
        self.timer.setInterval(20000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self._tick()

    # --- Construcción -----------------------------------------------------

    def _build(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(262)
        nav_layout = QVBoxLayout(sidebar)
        nav_layout.setContentsMargins(14, 18, 14, 18)
        nav_layout.setSpacing(6)
        brand = QLabel("🥘 LONCHI")
        brand.setStyleSheet("color:white;font-size:26px;font-weight:900;padding:2px 6px")
        nav_layout.addWidget(brand)
        slogan = QLabel("Tu lonchería, más fácil")
        slogan.setStyleSheet("color:#D9C7B6;font-size:13px;padding:0 6px 12px 6px")
        nav_layout.addWidget(slogan)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for key, (text, permission, _cls, primary) in PAGES.items():
            if permission is None:
                continue
            if primary:
                button = QPushButton(text)
                button.setObjectName("nav")
            else:
                button = QPushButton(text)
                button.setObjectName("navSmall")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, k=key: self.go(k))
            nav_layout.addWidget(button)
            self.nav_buttons[key] = button
            self.group.addButton(button)
        nav_layout.addStretch(1)
        self.employee_label = QLabel("")
        self.employee_label.setStyleSheet("color:#D9C7B6;font-size:13px;padding:8px 6px")
        self.employee_label.setWordWrap(True)
        nav_layout.addWidget(self.employee_label)
        self.switch_button = QPushButton("🔑 Cambiar de empleado")
        self.switch_button.setObjectName("navSmall")
        self.switch_button.clicked.connect(self._switch_employee)
        nav_layout.addWidget(self.switch_button)
        help_button = QPushButton("❔ Ayuda")
        help_button.setObjectName("navSmall")
        help_button.clicked.connect(lambda: self.go("help"))
        nav_layout.addWidget(help_button)
        self.nav_buttons["help"] = help_button
        outer.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(74)
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(24, 10, 24, 10)
        self.business_label = label("", "h2")
        top_layout.addWidget(self.business_label)
        top_layout.addStretch(1)
        self.clock_label = label("", "hint")
        top_layout.addWidget(self.clock_label)
        self.cash_badge = label("", "badge")
        top_layout.addWidget(self.cash_badge)
        content_layout.addWidget(topbar)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)
        outer.addWidget(content, 1)

        self.statusBar().showMessage(f"Datos guardados en {self.ctx.paths.data} · funciona sin internet")
        self._refresh_topbar()

    def _refresh_topbar(self) -> None:
        self.business_label.setText(self.ctx.business_info().name)
        self.clock_label.setText(datetime.now().strftime("%d/%m/%Y  %H:%M"))
        session = self.ctx.cash.current_session()
        if session:
            self.cash_badge.setText("Caja abierta")
            self.cash_badge.setObjectName("badgeGreen")
        else:
            self.cash_badge.setText("Caja cerrada")
            self.cash_badge.setObjectName("badgeRed")
        self.cash_badge.setStyleSheet("")
        if self.ctx.staff:
            self.employee_label.setText(f"{self.ctx.staff.name}\n{ROLE_LABELS.get(self.ctx.staff.role, '')}")
        else:
            self.employee_label.setText("Modo configuración\nsin empleados")

    def _tick(self) -> None:
        self._refresh_topbar()

    # --- Permisos y navegación -------------------------------------------

    def _apply_permissions(self) -> None:
        for key, (_text, permission, _cls, _primary) in PAGES.items():
            if key not in self.nav_buttons:
                continue
            allowed = permission is None or self.ctx.can(permission)
            self.nav_buttons[key].setVisible(allowed)

    def _start_page(self) -> None:
        for key in PAGES:
            if key == "help":
                continue
            permission = PAGES[key][1]
            if permission and self.ctx.can(permission):
                self.go(key)
                return
        self.go("help")

    def go(self, key: str) -> None:
        if key not in PAGES:
            return
        text, permission, page_class, _primary = PAGES[key]
        if permission and not self.ctx.can(permission):
            show_error(self, "No tienes permiso para esta sección. Pide ayuda al dueño.")
            return
        if key not in self.pages:
            try:
                page = page_class(self.ctx)
            except Exception as exc:  # noqa: BLE001 - show the error instead of closing
                show_error(self, f"No se pudo abrir «{text}». {exc}")
                return
            self.pages[key] = page
            self.stack.addWidget(page)
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        button = self.nav_buttons.get(key)
        if button:
            button.setChecked(True)
        refresh = getattr(page, "refresh", None)
        if callable(refresh):
            try:
                refresh()
            except Exception as exc:  # noqa: BLE001
                show_error(self, f"No se pudo actualizar «{text}». {exc}")
        self._refresh_topbar()

    def _switch_employee(self) -> None:
        if not self.ctx.auth.has_staff():
            show_error(self, "No hay empleados registrados. Crea uno en «Empleados y ajustes».")
            return
        dialog = LoginDialog(self.ctx, self)
        if not dialog.exec() or dialog.staff is None:
            return
        self.ctx.staff = dialog.staff
        self._apply_permissions()
        self._start_page()
        self._refresh_topbar()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        try:
            self.ctx.backups.auto_backup_if_needed(hours=6)
        except Exception:  # noqa: BLE001 - never block closing
            self.ctx.logger.warning("No se pudo respaldar al cerrar", exc_info=True)
        event.accept()
