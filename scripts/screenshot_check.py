"""Toma capturas de la interfaz en modo offscreen. Solo para revisión local."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from lonchi.services.context import build_context  # noqa: E402
from lonchi.ui.main_window import MainWindow  # noqa: E402
from lonchi.ui.theme import apply_theme  # noqa: E402


def main() -> int:
    root = tempfile.mkdtemp(prefix="lonchi-shot-")
    ctx = build_context(root, auto_backup=False)
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(ctx)
    window.resize(1360, 720)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.show()
    app.processEvents()
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir())
    out.mkdir(parents=True, exist_ok=True)
    window.go("sale")
    app.processEvents()
    sale_page = window.pages["sale"]
    tacos = next(p for p in ctx.catalog.list_products() if p["name"] == "Tacos")
    sale_page.account.add_product(int(tacos["id"]), 2)
    sale_page.account.add_product(int(tacos["id"]), 1, "sin cebolla")
    app.processEvents()
    sale_page.account.items_table.selectRow(0)
    app.processEvents()
    window.grab().save(str(out / "lonchi-venta.png"))

    from lonchi.ui.dialogs import PaymentDialog

    dialog = PaymentDialog(ctx, sale_page.account.order_id, window)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dialog.show()
    app.processEvents()
    dialog.grab().save(str(out / "lonchi-cobro.png"))
    dialog.close()

    for key in ("tables", "history", "menu", "cash", "reports", "settings"):
        window.go(key)
        app.processEvents()
        window.grab().save(str(out / f"lonchi-{key}.png"))

    from lonchi.ui.dialogs import LoginDialog, MasterDialog, UsersDialog

    for name, dialog in (
        ("login", LoginDialog(ctx)),
        ("master", MasterDialog(ctx)),
        ("users", UsersDialog(ctx)),
    ):
        dialog.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        dialog.show()
        app.processEvents()
        dialog.grab().save(str(out / f"lonchi-{name}.png"))
        dialog.close()
    window.close()
    print(f"Capturas en {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
