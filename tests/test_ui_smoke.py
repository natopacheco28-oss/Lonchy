"""Prueba de humo de la interfaz real en modo offscreen."""

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from lonchi.ui.account import AccountPanel  # noqa: E402
from lonchi.ui.dialogs import LoginDialog, PaymentDialog, SetupDialog  # noqa: E402
from lonchi.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def test_main_window_opens_every_page(ctx, app):
    window = MainWindow(ctx)
    try:
        for key in ("sale", "tables", "cash", "orders", "history", "menu", "inventory", "expenses", "reports", "settings", "backups", "help"):
            window.go(key)
            assert window.stack.currentWidget() is not None
    finally:
        window.close()


def test_account_panel_adds_product_and_totals(ctx, app, product_id):
    panel = AccountPanel(ctx, kind="mostrador")
    panel.add_product(product_id, 2)
    assert panel.order_id is not None
    assert ctx.orders.subtotal(panel.order_id) == 3600
    assert panel.total_label.text() == "$36.00"


def test_payment_dialog_builds_for_open_order(ctx, app, order_with_tacos, open_cash):
    dialog = PaymentDialog(ctx, order_with_tacos)
    assert dialog.total_cents == 3600
    dialog._set_tip_percent(10)
    assert dialog.total_cents == 3960
    dialog._set_method("efectivo")
    dialog.received.setValue(50)
    assert dialog.change_label.text() == "Cambio: $10.40"
    dialog.close()


def test_setup_and_login_dialogs(ctx, app):
    setup = SetupDialog(ctx)
    assert setup.pin_input is not None
    setup.close()
    ctx.auth.create_staff("Ana", "cajero", "1234")
    login = LoginDialog(ctx)
    login.user.setText("ana")
    login.password.setText("1234")
    login._login()
    assert login.staff is not None and login.staff.name == "Ana"
    login.password.setText("0000")
    login._login()
    assert login.staff.name == "Ana"


def test_pages_hidden_for_kitchen_role(ctx, app):
    ctx.auth.create_staff("Cocinera", "cocina", "2222")
    ctx.staff = ctx.auth.login("2222")
    window = MainWindow(ctx)
    try:
        assert window.nav_buttons["sale"].isHidden()
        assert "kitchen" not in window.nav_buttons
        assert window.stack.currentWidget() is window.pages["help"]
    finally:
        window.close()


def test_master_user_can_open_a_ticket(ctx, app, product_id):
    """El usuario maestro no está en la tabla staff: la cuenta debe abrir igual."""
    from lonchi.core.models import Staff

    ctx.staff = Staff(id=0, name="nato", role="dueno", username="nato")
    assert ctx.staff_id() is None
    panel = AccountPanel(ctx, kind="mostrador")
    panel.add_product(product_id, 1)
    assert panel.order_id is not None
    assert ctx.orders.subtotal(panel.order_id) == 1800


def test_master_user_opens_with_default_password(ctx, app):
    login = LoginDialog(ctx)
    login.user.setText("nato")
    login.password.setText("1208")
    login._login()
    assert login.staff is not None and login.staff.role == "dueno"
    login.close()
