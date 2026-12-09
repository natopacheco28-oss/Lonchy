"""Diálogos grandes y claros: cobrar, entrar con PIN, platillos, clientes."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
from lonchi.core.models import PAYMENT_METHODS, ROLE_LABELS, PaymentLine
from lonchi.core.money import fmt, percent_of
from lonchi.ui.theme import GREEN, ORANGE, RED
from lonchi.ui.widgets import (
    card,
    connect,
    hint,
    label,
    make_button,
    show_error,
    show_info,
    show_warning,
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
            printers = ctx.printer.printers()
            if not printers:
                message += "\n\nNo se encontró impresora. Revisa la configuración de Windows."
                return message
            try:
                ctx.printer.send_raw(data, printers[0])
                message += f"\n\nImpreso en: {printers[0]}"
            except LonchiError as exc:
                message += f"\n\nNo se pudo imprimir: {exc.message}"
        return message


class PaymentDialog(QDialog):
    """Cobro en efectivo, tarjeta, transferencia, mixto o fiado, con propina."""

    def __init__(self, ctx, order_id: int, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.order_id = order_id
        self.paid = None
        self.subtotal = ctx.orders.subtotal(order_id)
        self.tip_cents = 0
        self.method = "efectivo"
        self.setWindowTitle(f"Cobrar cuenta #{order_id}")
        self.setMinimumSize(720, 600)
        self._build()
        self._update_totals()

    # --- Construcción -----------------------------------------------------

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel(f"Cuenta #{self.order_id}")
        title.setObjectName("h1")
        header.addWidget(title)
        header.addStretch(1)
        self.total_label = QLabel()
        self.total_label.setObjectName("total")
        header.addWidget(self.total_label)
        outer.addLayout(header)

        from PySide6.QtWidgets import QFrame, QScrollArea

        body = QWidget()
        inner = QVBoxLayout(body)
        inner.setContentsMargins(0, 0, 6, 0)
        inner.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        # Propina
        tip_card, tip_layout = card(14, 10, soft=True)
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
        self.custom_tip = money_spin()
        self.custom_tip.setMinimumWidth(190)
        self.custom_tip.valueChanged.connect(self._custom_tip_changed)
        tip_row.addWidget(label("Otra:"))
        tip_row.addWidget(self.custom_tip)
        tip_layout.addLayout(tip_row)
        self.tip_hint = label("", "hint")
        tip_layout.addWidget(self.tip_hint)
        inner.addWidget(tip_card)

        # Forma de pago
        methods_card, methods_layout = card(14, 10, soft=True)
        methods_layout.addWidget(label("¿Cómo va a pagar?", "h2"))
        grid = QGridLayout()
        grid.setSpacing(10)
        self.method_buttons: dict[str, QPushButton] = {}
        method_options = list(PAYMENT_METHODS.items())[:3] + [("mixto", "Mixto")] + list(PAYMENT_METHODS.items())[3:]
        for index, (method, text) in enumerate(method_options):
            button = make_button(text, height=58)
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
        self.stack.addWidget(self._credit_page())
        inner.addWidget(self.stack)
        inner.addStretch(1)

        self.print_check = QCheckBox("Imprimir ticket si hay impresora conectada")
        outer.addWidget(self.print_check)

        buttons = QDialogButtonBox()
        cancel = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        cancel.setMinimumHeight(56)
        self.pay_button = buttons.addButton("✓ COBRAR", QDialogButtonBox.ButtonRole.AcceptRole)
        self.pay_button.setObjectName("success")
        self.pay_button.setMinimumHeight(62)
        self.pay_button.setMinimumWidth(240)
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
        for text, amount in (("Exacto", -1), ("$100", 10000), ("$200", 20000), ("$500", 50000), ("$1,000", 100000)):
            button = make_button(text, height=48)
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

    def _credit_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(label("Fiado: se apunta a la cuenta del cliente", "h2"))
        row = QHBoxLayout()
        self.customer_combo = QComboBox()
        self._load_customers()
        row.addWidget(self.customer_combo, 1)
        new_button = make_button("＋ Cliente nuevo")
        connect(new_button, self, self._new_customer)
        row.addWidget(new_button)
        layout.addLayout(row)
        return page

    # --- Datos ------------------------------------------------------------

    def _load_customers(self) -> None:
        self.customer_combo.clear()
        customers = self.ctx.credit.list_customers()
        if not customers:
            self.customer_combo.addItem("No hay clientes registrados", None)
            return
        for customer in customers:
            self.customer_combo.addItem(
                f"{customer['name']} — debe {fmt(int(customer['balance_cents']))}", int(customer["id"])
            )

    def _new_customer(self) -> None:
        dialog = CustomerDialog(self.ctx, self)
        if dialog.exec():
            self._load_customers()
            index = self.customer_combo.findData(dialog.customer_id)
            if index >= 0:
                self.customer_combo.setCurrentIndex(index)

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
        index = {"efectivo": 0, "tarjeta": 1, "transferencia": 2, "mixto": 3, "fiado": 4}[method]
        self.stack.setCurrentIndex(index)
        if method == "efectivo" and cents_from_spin(self.received) == 0:
            self.received.setValue((self.subtotal + self.tip_cents) / 100)
        if method == "mixto":
            self.mixed_cash.setValue((self.subtotal + self.tip_cents) / 200)
        if method == "fiado":
            self._load_customers()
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
            elif self.method == "mixto":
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
            else:
                customer_id = self.customer_combo.currentData()
                if not customer_id:
                    raise ValidationError("Para fiar, primero registra al cliente con el botón «Cliente nuevo».")
                payments = [PaymentLine("fiado", total)]
                result = self.ctx.payments.pay_order(
                    self.order_id, payments, tip_cents=self.tip_cents, customer_id=int(customer_id)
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
        layout.addWidget(hint("El dueño puede ver todo. El cajero vende y cobra. Cocina solo ve comandas. Nadie tiene una contraseña maestra."))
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
    """PIN pad. Sin empleados registrados no hay entrada posible: se configura primero."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.staff = None
        self.setWindowTitle("LONCHI — Entrar")
        self.setMinimumSize(460, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        title = QLabel("🥘 LONCHI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size:34px;font-weight:900;color:#E8590C")
        layout.addWidget(title)
        layout.addWidget(hint("Entra con tu PIN para empezar a vender."))
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin.setMaxLength(6)
        self.pin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pin.setObjectName("bigInput")
        self.pin.setPlaceholderText("PIN")
        layout.addWidget(self.pin)
        self.message = label("", "hint")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.message)
        keypad = QGridLayout()
        keypad.setSpacing(10)
        for number in range(1, 10):
            button = make_button(str(number), height=64)
            button.setStyleSheet("font-size:24px;font-weight:800")
            button.clicked.connect(lambda _=False, n=str(number): self._add_digit(n))
            keypad.addWidget(button, (number - 1) // 3, (number - 1) % 3)
        zero = make_button("0", height=64)
        zero.setStyleSheet("font-size:24px;font-weight:800")
        zero.clicked.connect(lambda: self._add_digit("0"))
        keypad.addWidget(zero, 3, 1)
        erase = make_button("⌫", height=64)
        erase.clicked.connect(lambda: self.pin.setText(self.pin.text()[:-1]))
        keypad.addWidget(erase, 3, 0)
        clear = make_button("Borrar", height=64)
        clear.clicked.connect(lambda: self.pin.clear())
        keypad.addWidget(clear, 3, 2)
        layout.addLayout(keypad)
        enter = make_button("ENTRAR", "success", height=68)
        enter.setMinimumHeight(68)
        connect(enter, self, self._login)
        layout.addWidget(enter)
        self.pin.returnPressed.connect(self._login)

    def _add_digit(self, digit: str) -> None:
        if len(self.pin.text()) < 6:
            self.pin.setText(self.pin.text() + digit)

    def _login(self) -> None:
        staff = self.ctx.auth.login(self.pin.text())
        if staff is None:
            self.message.setText("Ese PIN no es de nadie. Intenta otra vez.")
            self.pin.clear()
            return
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
        self.pin_input = QLineEdit()
        self.pin_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_input.setMaxLength(6)
        self.pin_input.setPlaceholderText("4 a 6 números")
        self.pin_confirm = QLineEdit()
        self.pin_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_confirm.setMaxLength(6)
        form.addRow("Nombre del negocio", self.business_input)
        form.addRow("Tu nombre", self.owner_input)
        form.addRow("PIN del dueño", self.pin_input)
        form.addRow("Repite el PIN", self.pin_confirm)
        layout.addLayout(form)
        layout.addWidget(hint("No hay contraseña maestra. Guarda tu PIN. Si lo olvidas, puedes restaurar un respaldo."))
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
            self.ctx.auth.create_staff(self.owner_input.text(), "dueno", pin)
        except LonchiError as exc:
            show_error(self, exc.message)
            return
        self.accept()
