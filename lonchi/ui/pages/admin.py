"""Empleados, respaldos y ayuda."""

from __future__ import annotations

from PySide6.QtCore import Qt

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.models import ROLE_LABELS
from lonchi.integrations import integration_status
from lonchi.ui.dialogs import StaffDialog
from lonchi.ui.widgets import (
    card,
    confirm,
    connect,
    fill_table,
    heading,
    hint,
    label,
    make_button,
    section_title,
    selected_id,
    show_error,
    show_info,
    show_warning,
    table,
)


class StaffPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(heading("Empleados y permisos", "Cada quien entra con su PIN. El dueño ve todo; el cajero cobra; cocina ve comandas."))
        header.addStretch(1)
        add = make_button("＋ Empleado nuevo", "primary", height=52)
        connect(add, self, self._new)
        header.addWidget(add)
        layout.addLayout(header)

        self.staff_table = table(["Nombre", "Puesto", "Estado"], stretch_column=0, height=220)
        layout.addWidget(self.staff_table, 1)
        buttons = QHBoxLayout()
        edit = make_button("✏ Editar", height=46)
        connect(edit, self, self._edit)
        toggle = make_button("Activar / desactivar", height=46)
        connect(toggle, self, self._toggle)
        buttons.addWidget(edit)
        buttons.addWidget(toggle)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addWidget(hint("No existe contraseña maestra ni llave escondida. Si nadie recuerda su PIN, el dueño puede cambiarlo desde aquí."))

        layout.addWidget(section_title("Datos del negocio y ticket"))
        settings_card, settings_layout = card(16, 10)
        form = QFormLayout()
        self.business_input = QLineEdit()
        self.address_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.footer_input = QLineEdit()
        self.width_input = QComboBox()
        self.width_input.addItem("58 mm (ticket angosto)", 58)
        self.width_input.addItem("80 mm (ticket normal)", 80)
        form.addRow("Nombre del negocio", self.business_input)
        form.addRow("Dirección", self.address_input)
        form.addRow("Teléfono", self.phone_input)
        form.addRow("Mensaje del ticket", self.footer_input)
        form.addRow("Ancho de impresora", self.width_input)
        settings_layout.addLayout(form)
        save = make_button("Guardar datos", "primary", height=50)
        connect(save, self, self._save_business)
        settings_layout.addWidget(save)
        layout.addWidget(settings_card)
        self.refresh()

    def refresh(self) -> None:
        staff = self.ctx.auth.list_staff()
        self.staff_table.setRowCount(len(staff))
        for row_index, person in enumerate(staff):
            from PySide6.QtWidgets import QTableWidgetItem

            values = [person.name, ROLE_LABELS.get(person.role, person.role), "Activo" if person.active else "Inactivo"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, person.id)
                self.staff_table.setItem(row_index, column, item)
        business = self.ctx.business_info()
        self.business_input.setText(business.name)
        self.address_input.setText(business.address)
        self.phone_input.setText(business.phone)
        self.footer_input.setText(business.footer)
        index = self.width_input.findData(business.printer_width_mm)
        self.width_input.setCurrentIndex(index if index >= 0 else 1)

    def _new(self) -> None:
        if StaffDialog(self.ctx, self).exec():
            self.refresh()

    def _selected(self) -> dict | None:
        staff_id = selected_id(self.staff_table)
        if staff_id is None:
            show_warning(self, "Toca el empleado.")
            return None
        for person in self.ctx.auth.list_staff():
            if person.id == staff_id:
                return {"id": person.id, "name": person.name, "role": person.role, "active": person.active}
        return None

    def _edit(self) -> None:
        person = self._selected()
        if not person:
            return
        if StaffDialog(self.ctx, self, person).exec():
            self.refresh()

    def _toggle(self) -> None:
        person = self._selected()
        if not person:
            return
        try:
            self.ctx.auth.set_active(person["id"], not person["active"])
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()

    def _save_business(self) -> None:
        try:
            self.ctx.save_business(
                self.business_input.text(),
                self.address_input.text(),
                self.phone_input.text(),
                self.footer_input.text(),
                int(self.width_input.currentData() or 80),
            )
        except Exception as exc:  # noqa: BLE001
            show_error(self, f"No se pudieron guardar los datos. {exc}")
            return
        show_info(self, "Datos guardados", "Los tickets y reportes ya usan estos datos.")


class BackupPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(heading("Respaldos", "Un respaldo guarda todo tu negocio en un archivo. Guárdalo en una memoria o en otra carpeta."))
        header.addStretch(1)
        create = make_button("💾 Hacer respaldo ahora", "primary", height=54)
        connect(create, self, self._create)
        header.addWidget(create)
        layout.addLayout(header)

        self.backups_table = table(["Archivo", "Creado", "Motivo", "Tamaño"], stretch_column=0, height=300)
        layout.addWidget(self.backups_table, 1)
        buttons = QHBoxLayout()
        restore = make_button("♻ Restaurar seleccionado", "danger", height=50)
        connect(restore, self, self._restore)
        folder = make_button("📂 Abrir carpeta", height=50)
        connect(folder, self, self._open_folder)
        buttons.addWidget(restore)
        buttons.addWidget(folder)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addWidget(hint("Al restaurar, LONCHI guarda primero una copia de la base actual. Después pide cerrar y abrir la aplicación."))

        status_card, status_layout = card(16, 6)
        status_layout.addWidget(section_title("Funciones que necesitan proveedor externo"))
        for key, text in integration_status().items():
            status_layout.addWidget(label(f"• {key.upper()}: {text}", "hint", wrap=True))
        status_layout.addWidget(hint("No se envía ningún dato del negocio a internet."))
        layout.addWidget(status_card)
        self.refresh()

    def refresh(self) -> None:
        backups = self.ctx.backups.list_backups()
        self.backups_table.setRowCount(len(backups))
        for row_index, backup in enumerate(backups):
            from PySide6.QtWidgets import QTableWidgetItem

            size_mb = backup["size_bytes"] / (1024 * 1024)
            values = [backup["name"], backup["created_at"][:16].replace("T", " "), backup["label"], f"{size_mb:.2f} MB"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, backup["path"])
                self.backups_table.setItem(row_index, column, item)
        if not backups:
            self.backups_table.setRowCount(1)
            from PySide6.QtWidgets import QTableWidgetItem

            self.backups_table.setItem(0, 0, QTableWidgetItem("Todavía no hay respaldos"))

    def _create(self) -> None:
        try:
            info = self.ctx.backups.create("manual")
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()
        show_info(self, "Respaldo creado", f"Se guardó:\n{info['path']}")

    def _restore(self) -> None:
        path = selected_id(self.backups_table, 0)
        row_index = self.backups_table.currentRow()
        if row_index < 0:
            show_warning(self, "Toca el respaldo que quieres restaurar.")
            return
        from PySide6.QtWidgets import QTableWidgetItem  # noqa: F401

        archive = self.backups_table.item(row_index, 0).data(Qt.ItemDataRole.UserRole)
        if not archive:
            return
        if not confirm(
            self,
            "Se reemplazarán los datos actuales con los del respaldo. LONCHI guarda antes una copia de seguridad.\n\n¿Restaurar?",
            "Restaurar respaldo",
        ):
            return
        try:
            result = self.ctx.backups.restore(str(archive))
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()
        show_info(
            self,
            "Respaldo restaurado",
            "Cierra LONCHI y ábrelo otra vez para trabajar con los datos restaurados.\n\n"
            f"Copia de seguridad creada en:\n{result['safety']}",
        )

    def _open_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.ctx.paths.backups)))


class HelpPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(10)
        layout.addWidget(heading("Ayuda rápida", "Todo se guarda en esta computadora. No necesitas internet."))
        text = QLabel()
        text.setWordWrap(True)
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setText(
            "<p style='font-size:16px'>"
            "<b>Cómo cobrar</b><br>"
            "1. Toca los platillos. Se agregan a la cuenta.<br>"
            "2. Toca el platillo y usa «+ 1», «− 1» o «Nota» para cambiarlo.<br>"
            "3. Toca «COBRAR», elige cómo paga y escribe cuánto te dio si es efectivo. "
            "LONCHI te dice el cambio.<br><br>"
            "<b>Mesas</b><br>"
            "Toca una mesa libre y agrega platillos. En la cuenta puedes mover la mesa, unir dos cuentas o dividirla.<br><br>"
            "<b>Cocina</b><br>"
            "Cada platillo tiene un botón de estado. Un toque lo pasa a preparando, luego lista y luego entregada.<br><br>"
            "<b>Caja</b><br>"
            "Abre la caja al empezar. Registra entradas y salidas. Al cerrar, haz el corte: escribes lo que contaste y "
            "LONCHI te dice si falta o sobra dinero.<br><br>"
            "<b>Fiado</b><br>"
            "En una venta elige la forma de pago «Fiado» y el cliente. Después registra abonos desde la sección Fiado.<br><br>"
            "<b>Si algo sale mal</b><br>"
            "LONCHI guarda un respaldo automático al abrir y al cerrar. También puedes hacer uno a mano en Respaldos. "
            "Ahí mismo puedes restaurar un respaldo anterior.<br><br>"
            "<b>PIN olvidado</b><br>"
            "No hay contraseña maestra. El dueño puede cambiar el PIN de cualquier empleado. Si nadie puede entrar, "
            "restaura un respaldo o pide ayuda a quien instaló el sistema.<br><br>"
            "<b>Dónde están mis datos</b><br>"
            f"{self.ctx.paths.data}<br><br>"
            f"Versión {self.ctx.version} · datos en esta computadora · sin internet."
            "</p>"
        )
        layout.addWidget(text, 1)
