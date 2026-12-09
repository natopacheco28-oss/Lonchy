"""Diálogos grandes y claros: cobrar, entrar con PIN, platillos, clientes."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError, ValidationError
from lonchi.core.models import PAYMENT_METHODS, ROLE_LABELS, PaymentLine, Staff
from lonchi.core.money import fmt, percent_of
from lonchi.services.license import wipe_installation
from lonchi.ui.theme import GREEN, ORANGE, RED
from lonchi.ui.widgets import (
    card,
    confirm,
    connect,
    hint,
    label,
    make_button,
    selected_id,
    show_error,
    show_info,
    show_warning,
    table,
)

log = logging.getLogger("lonchi.ui.dialogs")


def money_spin(value: int = 0, big: bool = False) -> QDoubleSpinBox:
    spin = QDoubleSpinBox()
    spin.setDecimals(2)
    spin.setMaximum(999999.99)
    spin.setMinimum(0)
    spin.setPrefix("$ ")
    spin.setGroupSeparatorShown(True)
    spin.setValue(value / 100)
    spin.setAlignment(Qt.AlignmentFlag.AlignRight)
    if big:
        spin.setObjectName("bigInput")
    return spin


def cents_from_spin(spin: QDoubleSpinBox) -> int:
    return int(round(spin.value() * 100))


class TicketActions:
    """Save the ticket file and try the printer only when asked."""

    @staticmethod
    def deliver(ctx, order_id: int, want_print: bool) -> str:
        try:
            data = ctx.ticket_bytes(order_id)
            path = ctx.printer.save(data, f"ticket-{order_id}")
        except Exception:  # noqa: BLE001 - a ticket problem must not undo the sale
            log.exception("No se pudo guardar el ticket")
            return "La venta quedó guardada, pero no se pudo escribir el archivo del ticket."
        message = f"Ticket guardado en:\n{path}"
        if want_print:
            target = ctx.print_target()
            if not target:
                message += "\n\nNo se encontró impresora. Revisa Ajustes de Windows o Configuraciones."
                return message
            try:
                ctx.printer.send_raw(data, target)
                message += f"\n\nImpreso en: {target}"
            except LonchiError as exc:
                message += f"\n\nNo se pudo imprimir: {exc.message}"
        return message


class PaymentDialog(QDialog):
    """Cobro en efectivo, tarjeta, transferencia o mixto, con propina."""

    def __init__(self, ctx, order_id: int, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.order_id = order_id
        self.paid = None
        self.subtotal = ctx.orders.subtotal(order_id)
        self.tip_cents = 0
        self.method = "efectivo"
        self.setWindowTitle(f"Cobrar cuenta #{order_id}")
        self.setMinimumSize(560, 560)
        self.resize(620, 650)
        self._build()
        self._update_totals()

    # --- Construcción -----------------------------------------------------

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel(f"Cuenta #{self.order_id}")
        title.setObjectName("h2")
        header.addWidget(title)
        header.addStretch(1)
        self.total_label = QLabel()
        self.total_label.setObjectName("total")
        header.addWidget(self.total_label)
        outer.addLayout(header)

        from PySide6.QtWidgets import QFrame, QScrollArea

        body = QWidget()
        inner = QVBoxLayout(body)
        inner.setContentsMargins(0, 0, 4, 0)
        inner.setSpacing(8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        # Propina
        tip_card, tip_layout = card(10, 6, soft=True)
        tip_layout.addWidget(label("¿Deja propina?", "h2"))
        tip_row = QHBoxLayout()
        self.tip_buttons: list[QPushButton] = []
        for text, percent in (("Sin propina", 0), ("10%", 10), ("15%", 15)):
            button = make_button(text)
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, p=percent: self._set_tip_percent(p))
            tip_row.addWidget(button)
            self.tip_buttons.append(button)
        self.tip_buttons[0].setChecked(True)
        tip_row.addStretch(1)
        tip_layout.addLayout(tip_row)
        other_row = QHBoxLayout()
        other_row.setSpacing(6)
        self.tip_hint = label("", "hint")
        other_row.addWidget(self.tip_hint, 1)
        other_row.addWidget(label("Otra cantidad:"))
        self.custom_tip = money_spin()
        self.custom_tip.setFixedWidth(150)
        self.custom_tip.valueChanged.connect(self._custom_tip_changed)
        other_row.addWidget(self.custom_tip)
        tip_layout.addLayout(other_row)
        inner.addWidget(tip_card)

        # Forma de pago
        methods_card, methods_layout = card(10, 6, soft=True)
        methods_layout.addWidget(label("¿Cómo va a pagar?", "h2"))
        grid = QGridLayout()
        grid.setSpacing(6)
        self.method_buttons: dict[str, QPushButton] = {}
        method_options = [
            ("efectivo", PAYMENT_METHODS["efectivo"]),
            ("tarjeta", PAYMENT_METHODS["tarjeta"]),
            ("transferencia", PAYMENT_METHODS["transferencia"]),
            ("mixto", "Mixto"),
        ]
        for index, (method, text) in enumerate(method_options):
            button = make_button(text, height=40)
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, m=method: self._set_method(m))
            grid.addWidget(button, index // 3, index % 3)
            self.method_buttons[method] = button
        methods_layout.addLayout(grid)
        inner.addWidget(methods_card)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._cash_page())
        self.stack.addWidget(self._plain_page("Tarjeta", "Referencia del voucher (opcional)"))
        self.stack.addWidget(self._plain_page("Transferencia", "Referencia o folio (opcional)"))
        self.stack.addWidget(self._mixed_page())
        inner.addWidget(self.stack)
        inner.addStretch(1)

        self.print_check = QCheckBox("Imprimir ticket si hay impresora conectada")
        outer.addWidget(self.print_check)

        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        cancel.setMinimumHeight(44)
        self.pay_button = buttons.addButton("✓ COBRAR", QDialogButtonBox.ButtonRole.AcceptRole)
        self.pay_button.setObjectName("success")
        self.pay_button.setMinimumHeight(46)
        self.pay_button.setMinimumWidth(170)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._pay)
        outer.addWidget(buttons)

        self._set_method("efectivo")

    def _cash_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(label("¿Cuánto te dio el cliente?", "h2"))
        self.received = money_spin(big=True)
        self.received.valueChanged.connect(self._update_totals)
        layout.addWidget(self.received)
        quick = QHBoxLayout()
        quick.setSpacing(6)
        for text, amount in (("Exacto", -1), ("$100", 10000), ("$200", 20000), ("$500", 50000), ("$1,000", 100000)):
            button = make_button(text, height=36)
            button.clicked.connect(lambda _=False, a=amount: self._quick_cash(a))
            quick.addWidget(button)
        layout.addLayout(quick)
        self.change_label = QLabel()
        self.change_label.setObjectName("moneyGood")
        layout.addWidget(self.change_label)
        return page

    def _plain_page(self, title: str, placeholder: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(label(f"Pago con {title.lower()}", "h2"))
        self.reference_input = QLineEdit()
        self.reference_input.setPlaceholderText(placeholder)
        layout.addWidget(self.reference_input)
        return page

    def _mixed_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(label("Pago mixto", "h2"))
        form = QFormLayout()
        self.mixed_cash = money_spin()
        self.mixed_cash.setObjectName("bigInput")
        self.mixed_cash.valueChanged.connect(self._update_totals)
        form.addRow("Efectivo:", self.mixed_cash)
        self.mixed_other = QComboBox()
        self.mixed_other.addItem("Tarjeta", "tarjeta")
        self.mixed_other.addItem("Transferencia", "transferencia")
        form.addRow("El resto con:", self.mixed_other)
        layout.addLayout(form)
        self.mixed_hint = label("", "hint")
        layout.addWidget(self.mixed_hint)
        return page

    # --- Estado -----------------------------------------------------------

    def _set_tip_percent(self, percent: int) -> None:
        for index, candidate in enumerate((0, 10, 15)):
            self.tip_buttons[index].setChecked(candidate == percent)
        self.tip_cents = percent_of(self.subtotal, percent) if percent else 0
        self.custom_tip.blockSignals(True)
        self.custom_tip.setValue(0)
        self.custom_tip.blockSignals(False)
        self.tip_hint.setText(
            f"Propina {percent}% = {fmt(self.tip_cents)}" if percent else "Sin propina."
        )
        self._update_totals()

    def _custom_tip_changed(self) -> None:
        cents = cents_from_spin(self.custom_tip)
        if cents:
            for button in self.tip_buttons:
                button.setChecked(False)
            self.tip_cents = cents
            self.tip_hint.setText(f"Propina de {fmt(cents)}")
        self._update_totals()

    def _set_method(self, method: str) -> None:
        self.method = method
        for name, button in self.method_buttons.items():
            button.setChecked(name == method)
        index = {"efectivo": 0, "tarjeta": 1, "transferencia": 2, "mixto": 3}.get(method, 0)
        self.stack.setCurrentIndex(index)
        if method == "efectivo" and cents_from_spin(self.received) == 0:
            self.received.setValue((self.subtotal + self.tip_cents) / 100)
        if method == "mixto":
            self.mixed_cash.setValue((self.subtotal + self.tip_cents) / 200)
        self._update_totals()

    def _quick_cash(self, amount: int) -> None:
        if amount < 0:
            target = self.subtotal + self.tip_cents
        else:
            target = amount
        self.received.setValue(target / 100)

    @property
    def total_cents(self) -> int:
        return self.subtotal + self.tip_cents

    def _update_totals(self) -> None:
        total = self.total_cents
        self.total_label.setText(fmt(total))
        received = cents_from_spin(self.received)
        if self.method == "efectivo":
            if received >= total:
                self.change_label.setText(f"Cambio: {fmt(received - total)}")
                self.change_label.setObjectName("moneyGood")
            else:
                self.change_label.setText(f"Faltan: {fmt(total - received)}")
                self.change_label.setObjectName("moneyBad")
            self.change_label.setStyleSheet("")
        elif self.method == "mixto":
            other = max(0, total - cents_from_spin(self.mixed_cash))
            self.mixed_hint.setText(
                f"Cobras {fmt(cents_from_spin(self.mixed_cash))} en efectivo y {fmt(other)} con "
                f"{self.mixed_other.currentText().lower()}."
            )
        if self.method == "efectivo":
            self.stack.setCurrentIndex(0)

    # --- Cobro ------------------------------------------------------------

    def _pay(self) -> None:
        total = self.total_cents
        try:
            if self.method == "efectivo":
                payments = [PaymentLine("efectivo", total)]
                received = cents_from_spin(self.received)
                if received < total:
                    raise ValidationError(f"Faltan {fmt(total - received)}. Revisa cuánto recibiste.")
                result = self.ctx.payments.pay_order(
                    self.order_id, payments, tip_cents=self.tip_cents, cash_received_cents=received
                )
            elif self.method in {"tarjeta", "transferencia"}:
                payments = [PaymentLine(self.method, total, self.reference_input.text().strip())]
                result = self.ctx.payments.pay_order(self.order_id, payments, tip_cents=self.tip_cents)
            else:
                cash = cents_from_spin(self.mixed_cash)
                other = max(0, total - cash)
                if cash <= 0 or other <= 0:
                    raise ValidationError("En pago mixto, escribe cuánto va en efectivo. El resto va con tarjeta.")
                payments = [
                    PaymentLine("efectivo", cash),
                    PaymentLine(self.mixed_other.currentData(), other),
                ]
                result = self.ctx.payments.pay_order(
                    self.order_id, payments, tip_cents=self.tip_cents, cash_received_cents=cash
                )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.paid = result
        delivery = TicketActions.deliver(self.ctx, self.order_id, self.print_check.isChecked())
        self._show_result(result)
        log.info("Ticket: %s", delivery)
        self.accept()

    def _show_result(self, result) -> None:
        lines = [f"Cuenta #{result.order_id} cobrada", f"Total: {fmt(result.total_cents)}"]
        if result.change_cents:
            lines.append(f"Cambio: {fmt(result.change_cents)}")
        if result.credit_cents:
            lines.append(f"Quedó fiado: {fmt(result.credit_cents)}")
        if result.tip_cents:
            lines.append(f"Propina: {fmt(result.tip_cents)}")
        show_info(self, "¡Venta lista!", "\n".join(lines))


class CustomerDialog(QDialog):
    def __init__(self, ctx, parent=None, customer: dict | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.customer = customer
        self.customer_id: int | None = None
        self.setWindowTitle("Cliente nuevo" if customer is None else "Datos del cliente")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        form = QFormLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nombre del cliente")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Teléfono (opcional)")
        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Notas (opcional)")
        form.addRow("Nombre", self.name_input)
        form.addRow("Teléfono", self.phone_input)
        form.addRow("Notas", self.notes_input)
        layout.addLayout(form)
        if customer:
            self.name_input.setText(customer.get("name", ""))
            self.phone_input.setText(customer.get("phone") or "")
            self.notes_input.setText(customer.get("notes") or "")
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        save.setMinimumHeight(50)
        cancel.setMinimumHeight(50)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)

    def _save(self) -> None:
        try:
            if self.customer:
                self.ctx.credit.update_customer(
                    int(self.customer["id"]), self.name_input.text(), self.phone_input.text(), self.notes_input.text()
                )
                self.customer_id = int(self.customer["id"])
            else:
                self.customer_id = self.ctx.credit.create_customer(
                    self.name_input.text(), self.phone_input.text(), self.notes_input.text()
                )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class ProductDialog(QDialog):
    def __init__(self, ctx, parent=None, product: dict | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.product = product
        self.photo_path = product.get("photo_path") if product else None
        self.setWindowTitle("Platillo nuevo" if product is None else "Editar platillo")
        self.setMinimumWidth(620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        form = QFormLayout()
        self.name_input = QLineEdit()
        self.category_input = QComboBox()
        self.category_input.setEditable(True)
        self.category_input.addItems(ctx.catalog.categories() or ["Comida", "Antojitos", "Bebidas", "Postres", "Extras"])
        self.price_input = money_spin()
        self.photo_label = QLabel("Sin foto")
        choose_photo = make_button("＋ Elegir foto")
        connect(choose_photo, self, self._choose_photo)
        photo_row = QHBoxLayout()
        photo_row.addWidget(self.photo_label)
        photo_row.addWidget(choose_photo)
        form.addRow("Nombre", self.name_input)
        form.addRow("Categoría", self.category_input)
        form.addRow("Precio", self.price_input)
        form.addRow("Foto", photo_row)
        layout.addLayout(form)

        self.package_check = QCheckBox("Es un paquete (incluye varios platillos)")
        layout.addWidget(self.package_check)
        self.package_box = QGroupBox("Qué incluye el paquete")
        package_layout = QVBoxLayout(self.package_box)
        self.package_table = QTableWidget(0, 2)
        self.package_table.setHorizontalHeaderLabels(["Qué incluye", "Cantidad"])
        self.package_table.horizontalHeader().setStretchLastSection(False)
        self.package_table.horizontalHeader().setSectionResizeMode(0, self.package_table.horizontalHeader().ResizeMode.Stretch)
        self.package_table.setMinimumHeight(140)
        package_layout.addWidget(self.package_table)
        add_row = make_button("＋ Agregar renglón")
        connect(add_row, self, self._add_package_row)
        package_layout.addWidget(add_row)
        self.package_box.setVisible(False)
        self.package_check.toggled.connect(self.package_box.setVisible)
        layout.addWidget(self.package_box)

        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        save.setMinimumHeight(52)
        cancel.setMinimumHeight(52)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)

        if product:
            self.name_input.setText(product["name"])
            self.category_input.setCurrentText(product["category"])
            self.price_input.setValue(int(product["price_cents"]) / 100)
            self.photo_label.setText(Path(self.photo_path).name if self.photo_path else "Sin foto")
            self.package_check.setChecked(bool(product["is_package"]))
            for component in ctx.catalog.components(int(product["id"])):
                self._pack_row(component["name"], int(component["qty"]))

    def _pack_row(self, name: str = "", qty: int = 1) -> None:
        row_index = self.package_table.rowCount()
        self.package_table.insertRow(row_index)
        self.package_table.setItem(row_index, 0, QTableWidgetItem(name))
        self.package_table.setItem(row_index, 1, QTableWidgetItem(str(qty)))

    def _add_package_row(self) -> None:
        self._pack_row()

    def _choose_photo(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(self, "Elige una foto", "", "Imágenes (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        try:
            import shutil
            import uuid

            suffix = Path(path).suffix.lower()
            destination = self.ctx.paths.photos / f"platillo-{uuid.uuid4().hex[:10]}{suffix}"
            shutil.copyfile(path, destination)
            self.photo_path = str(destination)
            self.photo_label.setText(destination.name)
        except Exception:  # noqa: BLE001
            show_error(self, "No se pudo copiar la foto. Revisa que el archivo siga ahí.")

    def _save(self) -> None:
        components: list[tuple[str, int, int | None]] = []
        for row_index in range(self.package_table.rowCount()):
            name_item = self.package_table.item(row_index, 0)
            qty_item = self.package_table.item(row_index, 1)
            if name_item is None or not name_item.text().strip():
                continue
            try:
                qty = int(qty_item.text()) if qty_item else 1
            except ValueError:
                qty = 1
            components.append((name_item.text().strip(), max(1, qty), None))
        try:
            self.product_id = self.ctx.catalog.save_product(
                int(self.product["id"]) if self.product else None,
                self.name_input.text(),
                self.category_input.currentText(),
                cents_from_spin(self.price_input),
                self.photo_path,
                self.package_check.isChecked(),
                components,
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class StaffDialog(QDialog):
    def __init__(self, ctx, parent=None, staff: dict | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.staff = staff
        self.setWindowTitle("Empleado nuevo" if staff is None else "Editar empleado")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        form = QFormLayout()
        self.name_input = QLineEdit()
        self.role_input = QComboBox()
        for role, text in ROLE_LABELS.items():
            self.role_input.addItem(text, role)
        self.pin_input = QLineEdit()
        self.pin_input.setPlaceholderText("4 a 6 números")
        self.pin_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_input.setMaxLength(6)
        self.pin_confirm = QLineEdit()
        self.pin_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_confirm.setMaxLength(6)
        form.addRow("Nombre", self.name_input)
        form.addRow("Puesto", self.role_input)
        form.addRow("PIN", self.pin_input)
        form.addRow("Repite el PIN", self.pin_confirm)
        layout.addLayout(form)
        layout.addWidget(hint("El dueño puede ver todo. El cajero vende y cobra. Cocina solo ve comandas."))
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        save.setMinimumHeight(50)
        cancel.setMinimumHeight(50)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)
        if staff:
            self.name_input.setText(staff["name"])
            index = self.role_input.findData(staff["role"])
            if index >= 0:
                self.role_input.setCurrentIndex(index)
            self.pin_input.setPlaceholderText("Dejar vacío para no cambiarlo")

    def _save(self) -> None:
        pin = self.pin_input.text().strip()
        confirm = self.pin_confirm.text().strip()
        if pin != confirm:
            show_warning(self, "Los dos PIN no son iguales. Escríbelos otra vez.")
            return
        try:
            if self.staff:
                staff_id = int(self.staff["id"])
                self.ctx.auth.rename(staff_id, self.name_input.text())
                self.ctx.auth.set_role(staff_id, self.role_input.currentData())
                if pin:
                    self.ctx.auth.change_pin(staff_id, pin)
            else:
                if not pin:
                    raise ValidationError("Escribe un PIN de 4 a 6 números.")
                self.ctx.auth.create_staff(
                    self.name_input.text(), self.role_input.currentData(), pin
                )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class LoginDialog(QDialog):
    """Entrada con usuario y contraseña, como en los sistemas de restaurante."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.staff = None
        self.store = ctx.remember()
        self.setWindowTitle("LONCHI — Entrar")
        self.setMinimumWidth(450)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 26, 32, 26)
        layout.setSpacing(10)
        title = QLabel("🥘 LONCHI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size:32px;font-weight:900;color:#E8590C")
        layout.addWidget(title)
        layout.addWidget(hint("Entra con tu usuario y tu contraseña para empezar a vender."))
        form = QFormLayout()
        self.user = QLineEdit()
        self.user.setPlaceholderText("Usuario")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setMaxLength(6)
        self.password.setPlaceholderText("Contraseña")
        form.addRow("Usuario", self.user)
        form.addRow("Contraseña", self.password)
        layout.addLayout(form)
        self.remember_check = QCheckBox("Recordar usuario y contraseña")
        layout.addWidget(self.remember_check)
        self.message = label("", "hint")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.message)
        enter = make_button("ENTRAR", "success", height=46)
        connect(enter, self, self._login)
        layout.addWidget(enter)
        self.password.returnPressed.connect(self._login)
        saved = self.store.load()
        if saved:
            self.user.setText(saved[0])
            self.password.setText(saved[1])
            self.remember_check.setChecked(True)
            self.password.setFocus()
        else:
            self.user.setFocus()

    def _login(self) -> None:
        user = self.user.text().strip()
        password = self.password.text().strip()
        staff: Staff | None = None
        if user and user.lower() == self.ctx.master.user.lower() and self.ctx.master.verify(password):
            staff = Staff(id=0, name=self.ctx.master.user, role="dueno", username=self.ctx.master.user)
        else:
            staff = self.ctx.auth.login_user(user, password)
        if staff is None:
            self.message.setText("El usuario o la contraseña no son correctos.")
            self.password.clear()
            self.password.setFocus()
            return
        if self.remember_check.isChecked():
            self.store.save(user, password)
        else:
            self.store.clear()
        self.staff = staff
        self.accept()


class SetupDialog(QDialog):
    """Primeros pasos: nombre del negocio y PIN del dueño."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.skipped = False
        self.setWindowTitle("LONCHI — Primeros pasos")
        self.setMinimumWidth(620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 24, 30, 24)
        layout.addWidget(label("¡Bienvenido a LONCHI!", "h1"))
        layout.addWidget(hint("Vamos a dejar lista tu lonchería. Puedes cambiar todo después."))
        form = QFormLayout()
        self.business_input = QLineEdit(ctx.business_info().name)
        self.business_input.setPlaceholderText("Ejemplo: Lonchería Doña Mari")
        self.owner_input = QLineEdit()
        self.owner_input.setPlaceholderText("Tu nombre")
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Para entrar al sistema, por ejemplo: mari")
        self.pin_input = QLineEdit()
        self.pin_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_input.setMaxLength(6)
        self.pin_input.setPlaceholderText("4 a 6 números")
        self.pin_confirm = QLineEdit()
        self.pin_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_confirm.setMaxLength(6)
        form.addRow("Nombre del negocio", self.business_input)
        form.addRow("Tu nombre", self.owner_input)
        form.addRow("Usuario", self.username_input)
        form.addRow("Contraseña", self.pin_input)
        form.addRow("Repite la contraseña", self.pin_confirm)
        layout.addLayout(form)
        layout.addWidget(hint("Guarda tu usuario y contraseña. Si los olvidas, puedes restaurar un respaldo."))
        buttons = QDialogButtonBox()
        later = buttons.addButton("Ahora no", QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton("Empezar a vender", QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("success")
        save.setMinimumHeight(56)
        later.setMinimumHeight(56)
        buttons.rejected.connect(self._skip)
        buttons.accepted.connect(self._save)
        layout.addWidget(buttons)

    def _skip(self) -> None:
        self.skipped = True
        self.accept()

    def _save(self) -> None:
        pin = self.pin_input.text().strip()
        if pin != self.pin_confirm.text().strip():
            show_warning(self, "Los dos PIN no son iguales. Escríbelos otra vez.")
            return
        try:
            self.ctx.save_business(
                self.business_input.text(),
                self.ctx.settings.get("business_address", ""),
                self.ctx.settings.get("business_phone", ""),
                self.ctx.settings.get("ticket_footer", "¡Gracias por su visita!"),
                int(self.ctx.settings.get("printer_width_mm", "80") or 80),
            )
            self.ctx.auth.create_staff(
                self.owner_input.text(), "dueno", pin, self.username_input.text().strip() or None
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()


class MasterPasswordDialog(QDialog):
    """Ask the installation password. Used for menu changes and Ctrl+P."""

    def __init__(self, ctx, parent=None, title: str = "Acceso de instalación"):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(10)
        layout.addWidget(label("Contraseña maestra", "h1"))
        layout.addWidget(hint("Solo el instalador del sistema conoce esta contraseña."))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setMaxLength(6)
        self.password.setObjectName("bigInput")
        self.password.setPlaceholderText("Contraseña maestra")
        layout.addWidget(self.password)
        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        enter = buttons.addButton("Entrar", QDialogButtonBox.ButtonRole.AcceptRole)
        enter.setObjectName("primary")
        cancel.setMinimumHeight(40)
        enter.setMinimumHeight(40)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._check)
        layout.addWidget(buttons)
        self.password.returnPressed.connect(self._check)

    def _check(self) -> None:
        if self.ctx.master.verify(self.password.text()):
            self.accept()
            return
        show_warning(self, "La contraseña maestra no es correcta.")
        self.password.clear()
        self.password.setFocus()


def ask_master(ctx, parent=None) -> bool:
    return MasterPasswordDialog(ctx, parent).exec() == QDialog.DialogCode.Accepted


class MasterDialog(QDialog):
    """Control of the installation: master user and full reset."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Control de instalación")
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(10)
        layout.addWidget(label("Control de instalación", "h1"))
        layout.addWidget(hint("Este apartado no aparece en Configuraciones."))
        form = QFormLayout()
        self.user_input = QLineEdit(ctx.master.user)
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMaxLength(6)
        self.password_input.setPlaceholderText("Dejar vacío para no cambiarla")
        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_input.setMaxLength(6)
        form.addRow("Usuario maestro", self.user_input)
        form.addRow("Contraseña nueva", self.password_input)
        form.addRow("Repite la contraseña", self.confirm_input)
        layout.addLayout(form)
        save = make_button("Guardar cambios", "primary")
        connect(save, self, self._save)
        layout.addWidget(save)
        layout.addSpacing(6)
        layout.addWidget(label("Restablecer el software", "h2"))
        layout.addWidget(
            hint("Borra la base de datos y todo lo configurado: ventas, platillos, usuarios y respaldos. No se puede deshacer.")
        )
        reset = make_button("🧨 Restablecer todo el software", "danger")
        connect(reset, self, self._reset)
        layout.addWidget(reset)
        close = make_button("Cerrar")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def _save(self) -> None:
        password = self.password_input.text().strip()
        if password != self.confirm_input.text().strip():
            show_warning(self, "Las dos contraseñas no son iguales.")
            return
        try:
            self.ctx.master.change(self.user_input.text(), password or None)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        show_info(self, "Datos guardados", "El acceso de instalación quedó actualizado.")
        self.accept()

    def _reset(self) -> None:
        if not confirm(
            self,
            "Se borrarán la base de datos, los platillos, las ventas y todo lo configurado.\n\n¿Restablecer el software?",
            "Restablecer todo",
        ):
            return
        if not confirm(
            self,
            "Esta acción no se puede deshacer. La próxima vez que abras LONCHI empezará como nuevo.\n\n¿Seguro?",
            "Última confirmación",
        ):
            return
        timer = getattr(self.parent(), "timer", None)
        if timer is not None:
            timer.stop()
        wipe_installation(self.ctx.paths)
        show_info(self, "Software restablecido", "Se borraron los datos. Abre LONCHI otra vez para empezar de nuevo.")
        application = QApplication.instance()
        if application is not None:
            application.quit()
        self.accept()


class UsersDialog(QDialog):
    """Give access to the people that use the business on this computer."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Usuarios del sistema")
        self.setMinimumSize(700, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(8)
        layout.addWidget(label("Usuarios del sistema", "h1"))
        layout.addWidget(hint("Da de alta a cada persona que usará LONCHI. Cada una entra con su usuario y contraseña."))
        self.users_table = table(["Nombre", "Usuario", "Puesto", "Estado"], stretch_column=0, height=220)
        layout.addWidget(self.users_table, 1)
        form = QGridLayout()
        form.setSpacing(6)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Nombre")
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Usuario")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMaxLength(6)
        self.password_input.setPlaceholderText("4 a 6 números")
        self.role_input = QComboBox()
        for role, text in ROLE_LABELS.items():
            self.role_input.addItem(text, role)
        form.addWidget(self.name_input, 0, 0)
        form.addWidget(self.username_input, 0, 1)
        form.addWidget(self.password_input, 0, 2)
        form.addWidget(self.role_input, 0, 3)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        add = make_button("＋ Agregar usuario", "primary")
        connect(add, self, self._add)
        delete = make_button("Eliminar usuario", "danger")
        connect(delete, self, self._delete)
        buttons.addWidget(add)
        buttons.addWidget(delete)
        buttons.addStretch(1)
        close = make_button("Cerrar")
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self) -> None:
        people = self.ctx.auth.list_staff()
        self.users_table.setRowCount(len(people))
        for index, person in enumerate(people):
            values = [
                person.name,
                person.username,
                ROLE_LABELS.get(person.role, person.role),
                "Activo" if person.active else "Inactivo",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, person.id)
                self.users_table.setItem(index, column, item)

    def _add(self) -> None:
        try:
            self.ctx.auth.create_staff(
                self.name_input.text(),
                str(self.role_input.currentData()),
                self.password_input.text(),
                self.username_input.text().strip() or None,
            )
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.name_input.clear()
        self.username_input.clear()
        self.password_input.clear()
        self.refresh()

    def _delete(self) -> None:
        staff_id = selected_id(self.users_table)
        if staff_id is None:
            show_warning(self, "Toca el usuario que quieres eliminar.")
            return
        if not confirm(self, "Ese usuario ya no podrá entrar a LONCHI. ¿Eliminarlo?", "Eliminar usuario"):
            return
        try:
            self.ctx.auth.delete(staff_id)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.refresh()
