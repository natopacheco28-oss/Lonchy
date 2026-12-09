"""Piezas de interfaz reutilizables: botones grandes, tarjetas y ayudas."""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lonchi.core.errors import LonchiError
from lonchi.core.money import fmt, parse_money
from lonchi.ui.theme import BROWN, GREEN, MUTED, RED

log = logging.getLogger("lonchi.ui")


MAX_BUTTON_HEIGHT = 40


def make_button(text: str, kind: str | None = None, height: int | None = None) -> QPushButton:
    """Button with the theme size. Big heights are capped so nothing looks crowded."""
    button = QPushButton(text)
    if kind:
        button.setObjectName(kind)
    if height:
        button.setMinimumHeight(min(int(height), MAX_BUTTON_HEIGHT))
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def connect(button: QPushButton, parent: QWidget, func) -> None:
    """Run func with friendly error messages. Widget signal args are ignored."""

    def handler(*_args) -> None:
        try:
            func()
        except LonchiError as exc:
            show_error(parent, exc.message)
        except Exception:  # noqa: BLE001 - never crash the till
            log.exception("Error inesperado en la interfaz")
            show_error(parent, "Ocurrió un problema. Intenta de nuevo. Si sigue, cierra y abre LONCHI.")

    button.clicked.connect(handler)


def card(margins: int = 18, spacing: int = 12, soft: bool = False) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("cardSoft" if soft else "card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margins, margins, margins, margins)
    layout.setSpacing(spacing)
    return frame, layout


def heading(title: str, subtitle: str = "") -> QWidget:
    wrapper = QWidget()
    layout = QVBoxLayout(wrapper)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    label = QLabel(title)
    label.setObjectName("h1")
    label.setWordWrap(True)
    layout.addWidget(label)
    if subtitle:
        hint = QLabel(subtitle)
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
    return wrapper


def label(text: str, kind: str = "", wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if kind:
        widget.setObjectName(kind)
    widget.setWordWrap(wrap)
    return widget


def money(cents: int, kind: str = "totalSmall") -> QLabel:
    widget = QLabel(fmt(cents))
    widget.setObjectName(kind)
    widget.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return widget


def row(*widgets, spacing: int = 10) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    for widget in widgets:
        if widget is None:
            layout.addStretch(1)
        elif isinstance(widget, int):
            layout.addSpacing(widget)
        else:
            layout.addWidget(widget)
    return layout


def table(columns: list[str], stretch_column: int = 0, height: int | None = None) -> QTableWidget:
    widget = QTableWidget(0, len(columns))
    widget.setHorizontalHeaderLabels(columns)
    widget.verticalHeader().setVisible(False)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    widget.setAlternatingRowColors(True)
    header = widget.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(stretch_column, QHeaderView.ResizeMode.Stretch)
    header.setHighlightSections(False)
    widget.verticalHeader().setDefaultSectionSize(30)
    if height:
        widget.setMinimumHeight(height)
    return widget


def fill_table(widget: QTableWidget, rows: list[list], colors: dict[int, QColor] | None = None) -> None:
    widget.setRowCount(len(rows))
    for row_index, values in enumerate(rows):
        for column, value in enumerate(values):
            item = QTableWidgetItem("" if value is None else str(value))
            if column > 0 and isinstance(value, (int, float)) and not isinstance(value, bool):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if column == 0 and isinstance(value, int) and not isinstance(value, bool):
                item.setData(Qt.ItemDataRole.UserRole, value)
            widget.setItem(row_index, column, item)
        if colors and row_index in colors:
            for column in range(widget.columnCount()):
                cell = widget.item(row_index, column)
                if cell:
                    cell.setBackground(colors[row_index])
    widget.resizeRowsToContents()


def selected_id(widget: QTableWidget, column: int = 0) -> int | None:
    row_index = widget.currentRow()
    if row_index < 0:
        return None
    item = widget.item(row_index, column)
    if item is None:
        return None
    stored = item.data(Qt.ItemDataRole.UserRole)
    if stored is not None:
        return int(stored)
    text = item.text().strip().lstrip("#")
    return int(text) if text.isdigit() else None


def show_info(parent: QWidget, title: str, message: str) -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Information)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.button(QMessageBox.StandardButton.Ok).setText("Entendido")
    box.exec()


def show_warning(parent: QWidget, message: str, title: str = "Revisa esto") -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.button(QMessageBox.StandardButton.Ok).setText("Entendido")
    box.exec()


def show_error(parent: QWidget, message: str, title: str = "No se pudo hacer") -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Critical)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.button(QMessageBox.StandardButton.Ok).setText("Entendido")
    box.exec()


def confirm(parent: QWidget, message: str, title: str = "¿Estás seguro?") -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Question)
    box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    box.button(QMessageBox.StandardButton.Yes).setText("Sí, continuar")
    box.button(QMessageBox.StandardButton.No).setText("No, regresar")
    box.setDefaultButton(QMessageBox.StandardButton.No)
    return box.exec() == QMessageBox.StandardButton.Yes


def section_title(text: str) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName("h2")
    return widget


def hint(text: str) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName("hint")
    widget.setWordWrap(True)
    return widget


def badge(text: str, green: bool = False, red: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName("badgeRed" if red else "badgeGreen" if green else "badge")
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return widget


def parse_input(text: str) -> int:
    return parse_money(text)


def table_money_rows(rows: list[list], money_columns: set[int]) -> list[list]:
    """Format the given columns as money before filling a table."""
    result = []
    for values in rows:
        result.append([fmt(value) if index in money_columns and isinstance(value, int) else value for index, value in enumerate(values)])
    return result


__all__ = [
    "BROWN",
    "GREEN",
    "MUTED",
    "RED",
    "badge",
    "card",
    "confirm",
    "connect",
    "fill_table",
    "heading",
    "hint",
    "label",
    "make_button",
    "money",
    "parse_input",
    "row",
    "section_title",
    "selected_id",
    "show_error",
    "show_info",
    "show_warning",
    "table",
    "table_money_rows",
]
