"""Arranque de LONCHI: base de datos, tema, acceso con PIN y ventana."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from lonchi.services.context import build_context
from lonchi.ui.dialogs import LoginDialog, SetupDialog
from lonchi.ui.main_window import MainWindow
from lonchi.ui.theme import apply_theme


def _icon_path() -> Path | None:
    name = "lonchi.ico"
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    candidate = base / "assets" / name
    if candidate.exists():
        return candidate
    candidate = base / name
    if candidate.exists():
        return candidate
    return None


def run() -> int:
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LONCHI.POS")
        except Exception:  # noqa: BLE001
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("LONCHI")
    app.setApplicationDisplayName("LONCHI")
    icon_path = _icon_path()
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))
    apply_theme(app)
    try:
        ctx = build_context()
    except Exception as exc:  # noqa: BLE001 - no console for the end user
        logging.getLogger("lonchi").exception("No se pudo iniciar la base de datos")
        QMessageBox.critical(
            None,
            "LONCHI no pudo abrir",
            "No se pudo abrir la base de datos.\n\n"
            "Revisa que la carpeta «data» no esté en una unidad desconectada.\n"
            f"Detalle: {exc}",
        )
        return 1

    if not ctx.auth.has_staff():
        SetupDialog(ctx).exec()
    login = LoginDialog(ctx)
    if not login.exec() or login.staff is None:
        return 0
    ctx.staff = login.staff
    ctx.settings.set("setup_done", "1")

    window = MainWindow(ctx)
    if icon_path is not None:
        window.setWindowIcon(QIcon(str(icon_path)))
    window.showMaximized()
    code = app.exec()
    ctx.logger.info("LONCHI cerrado")
    return code
