"""Configuraciones: datos del negocio, logo, impresora y ancho del ticket."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.formats import format_datetime
from lonchi.services.printing import center, EscPos
from lonchi.ui.widgets import (
    connect,
    heading,
    hint,
    make_button,
    show_error,
    show_info,
    show_warning,
)


class SettingsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.logo_path = ctx.logo_path()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        layout.addWidget(
            heading(
                "Configuraciones",
                "Pon el nombre, la dirección, el logo y la impresora. Todo se guarda en esta computadora.",
            )
        )
        self.tabs = QTabWidget()
        self.tabs.addTab(self._business_tab(), "Negocio y logo")
        self.tabs.addTab(self._printer_tab(), "Impresora y ticket")
        layout.addWidget(self.tabs, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        save = make_button("Guardar cambios", "primary", height=40)
        connect(save, self, self._save)
        bottom.addWidget(save)
        layout.addLayout(bottom)
        self.refresh()

    # --- Pestañas ---------------------------------------------------------

    def _business_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)
        form = QFormLayout()
        self.business_input = QLineEdit()
        self.business_input.setPlaceholderText("Ejemplo: Lonchería Doña Mari")
        self.address_input = QLineEdit()
        self.address_input.setPlaceholderText("Calle, número y colonia")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Teléfono del local")
        self.footer_input = QLineEdit()
        self.footer_input.setPlaceholderText("Mensaje al pie del ticket")
        form.addRow("Nombre del local", self.business_input)
        form.addRow("Dirección", self.address_input)
        form.addRow("Teléfono", self.phone_input)
        form.addRow("Mensaje del ticket", self.footer_input)
        layout.addLayout(form)

        layout.addWidget(QLabel("Logo del local"))
        logo_row = QHBoxLayout()
        self.logo_preview = QLabel("Sin logo")
        self.logo_preview.setFixedSize(150, 70)
        self.logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_preview.setStyleSheet("border:1px dashed #EAD9CA;background:white;border-radius:8px")
        logo_row.addWidget(self.logo_preview)
        choose = make_button("🖼 Elegir logo")
        connect(choose, self, self._choose_logo)
        remove = make_button("Quitar logo")
        connect(remove, self, self._remove_logo)
        logo_row.addWidget(choose)
        logo_row.addWidget(remove)
        logo_row.addStretch(1)
        layout.addLayout(logo_row)
        layout.addWidget(hint("El logo se usa en la barra superior y ayuda a identificar el local."))
        layout.addStretch(1)
        return page

    def _printer_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)
        form = QFormLayout()
        self.printer_input = QComboBox()
        self.printer_input.setMinimumWidth(280)
        self.width_input = QComboBox()
        self.width_input.addItem("58 mm (ticket angosto)", 58)
        self.width_input.addItem("80 mm (ticket normal)", 80)
        printer_row = QHBoxLayout()
        printer_row.setSpacing(6)
        printer_row.addWidget(self.printer_input, 1)
        refresh = make_button("↻ Buscar impresoras")
        connect(refresh, self, self._refresh_printers)
        printer_row.addWidget(refresh)
        form.addRow("Impresora", printer_row)
        form.addRow("Ancho del papel", self.width_input)
        layout.addLayout(form)
        test = make_button("🖨 Imprimir prueba", height=40)
        connect(test, self, self._test_print)
        layout.addWidget(test)
        layout.addWidget(
            hint(
                "Si la impresora no aparece en la lista, instálala primero en Windows. "
                "El ticket también se guarda como archivo en la carpeta «tickets»."
            )
        )
        layout.addStretch(1)
        return page

    # --- Datos ------------------------------------------------------------

    def _load_printers(self) -> None:
        current = self.ctx.printer_name()
        self.printer_input.blockSignals(True)
        self.printer_input.clear()
        self.printer_input.addItem("La impresora predeterminada de Windows", "")
        names = self.ctx.printer.printers()
        for name in names:
            self.printer_input.addItem(name, name)
        if current and current not in names:
            self.printer_input.addItem(f"{current} (no está en Windows)", current)
            self.printer_input.model().item(self.printer_input.count() - 1).setEnabled(False)
        index = self.printer_input.findData(current)
        self.printer_input.setCurrentIndex(index if index >= 0 else 0)
        self.printer_input.blockSignals(False)
        if names:
            self.printer_input.setToolTip(f"{len(names)} impresora(s) encontradas en Windows.")
        else:
            self.printer_input.setToolTip(
                "No hay impresoras instaladas en Windows. Instala una y toca «Buscar impresoras»."
            )

    def _refresh_printers(self) -> None:
        self._load_printers()
        total = max(0, self.printer_input.count() - 1)
        if total:
            show_info(self, "Impresoras encontradas", f"Windows tiene {total} impresora(s) disponible(s).")
        else:
            show_warning(
                self,
                "Windows no tiene impresoras instaladas. Instálala en Configuración de Windows y toca otra vez «Buscar impresoras».",
            )

    def refresh(self) -> None:
        business = self.ctx.business_info()
        self.business_input.setText(business.name)
        self.address_input.setText(business.address)
        self.phone_input.setText(business.phone)
        self.footer_input.setText(business.footer)
        index = self.width_input.findData(business.printer_width_mm)
        self.width_input.setCurrentIndex(index if index >= 0 else 1)
        self._load_printers()
        self.logo_path = self.ctx.logo_path()
        self._show_logo()

    def _show_logo(self) -> None:
        pixmap = QPixmap(self.logo_path) if self.logo_path else QPixmap()
        if self.logo_path and not pixmap.isNull():
            self.logo_preview.setPixmap(
                pixmap.scaled(
                    146, 66, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
            self.logo_preview.setText("")
        else:
            self.logo_preview.setPixmap(QPixmap())
            self.logo_preview.setText("Sin logo")

    def _choose_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Elige el logo", "", "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not path:
            return
        try:
            suffix = Path(path).suffix.lower()
            destination = self.ctx.paths.photos / f"logo-{uuid.uuid4().hex[:10]}{suffix}"
            shutil.copyfile(path, destination)
        except OSError:
            show_error(self, "No se pudo copiar el logo. Revisa que el archivo siga ahí.")
            return
        self.logo_path = str(destination)
        self._show_logo()
        show_info(self, "Logo listo", "Toca «Guardar cambios» para usarlo en el sistema.")

    def _remove_logo(self) -> None:
        self.logo_path = ""
        self._show_logo()

    def _save(self) -> None:
        try:
            self.ctx.save_business(
                self.business_input.text(),
                self.address_input.text(),
                self.phone_input.text(),
                self.footer_input.text(),
                int(self.width_input.currentData() or 80),
                self.logo_path,
            )
            self.ctx.settings.set("printer_name", str(self.printer_input.currentData() or ""))
        except Exception as exc:  # noqa: BLE001 - show the reason instead of closing
            show_error(self, f"No se pudieron guardar los cambios. {exc}")
            return
        show_info(self, "Datos guardados", "Los tickets y reportes ya usan estos datos.")

    def _test_print(self) -> None:
        self.ctx.settings.set("printer_name", str(self.printer_input.currentData() or ""))
        info = self.ctx.business_info()
        width = info.ticket_width
        lines = [center(info.name.upper(), width)]
        if info.address:
            lines.append(center(info.address, width))
        lines.extend(["", center("PRUEBA DE IMPRESORA", width), center(format_datetime(datetime.now()), width), ""])
        data = EscPos(info.printer_width_mm).feed(1).text("\n".join(lines)).cut().bytes()
        try:
            path = self.ctx.printer.save(data, "prueba")
        except Exception as exc:  # noqa: BLE001
            show_error(self, f"No se pudo guardar la prueba. {exc}")
            return
        target = self.ctx.print_target()
        if not target:
            show_warning(
                self,
                f"No se encontró una impresora en Windows.\n\nLa prueba se guardó en:\n{path}",
            )
            return
        try:
            self.ctx.printer.send_raw(data, target)
        except LonchiError as exc:
            show_warning(self, f"{exc.message}\n\nLa prueba se guardó en:\n{path}")
            return
        show_info(self, "Prueba enviada", f"Se envió a: {target}")
