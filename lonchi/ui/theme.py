"""Marca y tema claro de LONCHI. Colores obligatorios del negocio."""

from __future__ import annotations

CREAM = "#FFF8EF"
ORANGE = "#E8590C"
GREEN = "#2F9E44"
RED = "#E03131"
BLUE = "#1C7ED6"
BROWN = "#3B2A20"

WHITE = "#FFFFFF"
BORDER = "#EAD9CA"
MUTED = "#7A6A5D"
SOFT_ORANGE = "#FDEBDD"
SOFT_GREEN = "#E7F5E9"
SOFT_RED = "#FDE8E8"
SOFT_BLUE = "#E7F0FB"

COLORS = {
    "crema": CREAM,
    "naranja": ORANGE,
    "verde": GREEN,
    "rojo": RED,
    "azul": BLUE,
    "cafe": BROWN,
    "blanco": WHITE,
    "borde": BORDER,
    "gris": MUTED,
}

STYLESHEET = f"""
* {{
    font-family: "Segoe UI", "Tahoma", sans-serif;
}}
QMainWindow, QDialog {{
    background: {CREAM};
    color: {BROWN};
}}
QWidget {{
    background: {CREAM};
    color: {BROWN};
    font-size: 16px;
}}
QLabel {{
    background: transparent;
}}
QLabel#h1 {{
    font-size: 30px;
    font-weight: 800;
    color: {BROWN};
}}
QLabel#h2 {{
    font-size: 21px;
    font-weight: 700;
    color: {BROWN};
}}
QLabel#hint {{
    font-size: 14px;
    color: {MUTED};
}}
QLabel#total {{
    font-size: 38px;
    font-weight: 900;
    color: {BROWN};
}}
QLabel#totalSmall {{
    font-size: 22px;
    font-weight: 800;
    color: {BROWN};
}}
QLabel#moneyGood {{
    font-size: 26px;
    font-weight: 800;
    color: {GREEN};
}}
QLabel#moneyBad {{
    font-size: 26px;
    font-weight: 800;
    color: {RED};
}}
QLabel#badge {{
    background: {SOFT_ORANGE};
    color: {ORANGE};
    border-radius: 11px;
    padding: 4px 12px;
    font-weight: 700;
}}
QLabel#badgeGreen {{
    background: {SOFT_GREEN};
    color: {GREEN};
    border-radius: 11px;
    padding: 4px 12px;
    font-weight: 700;
}}
QLabel#badgeRed {{
    background: {SOFT_RED};
    color: {RED};
    border-radius: 11px;
    padding: 4px 12px;
    font-weight: 700;
}}

QFrame#sidebar {{
    background: {BROWN};
    border-radius: 0px;
}}
QFrame#card {{
    background: {WHITE};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#cardSoft {{
    background: {WHITE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#topbar {{
    background: {WHITE};
    border-bottom: 1px solid {BORDER};
}}
QFrame#divider {{
    background: {BORDER};
    max-height: 1px;
    min-height: 1px;
}}

QPushButton {{
    background: {WHITE};
    color: {BROWN};
    border: 1px solid {BORDER};
    border-radius: 14px;
    padding: 10px 16px;
    min-height: 44px;
    font-size: 16px;
    font-weight: 600;
}}
QPushButton:hover {{
    border: 2px solid {ORANGE};
    background: {SOFT_ORANGE};
}}
QPushButton:checked {{
    border: 2px solid {ORANGE};
    background: {SOFT_ORANGE};
    font-weight: 800;
}}
QPushButton:focus {{
    border: 2px solid {BLUE};
}}
QPushButton:pressed {{
    background: {SOFT_ORANGE};
}}
QPushButton:disabled {{
    color: #B4A79B;
    background: #F5EDE4;
    border-color: {BORDER};
}}
QPushButton#primary {{
    background: {ORANGE};
    color: {WHITE};
    border: 2px solid {ORANGE};
    font-size: 19px;
    font-weight: 800;
}}
QPushButton#primary:hover {{
    background: #CF4E0A;
    border-color: #CF4E0A;
}}
QPushButton#success {{
    background: {GREEN};
    color: {WHITE};
    border: 2px solid {GREEN};
    font-size: 20px;
    font-weight: 800;
}}
QPushButton#success:hover {{
    background: #268038;
    border-color: #268038;
}}
QPushButton#danger {{
    background: {WHITE};
    color: {RED};
    border: 2px solid {RED};
    font-weight: 700;
}}
QPushButton#danger:hover {{
    background: {SOFT_RED};
}}
QPushButton#primary:disabled, QPushButton#success:disabled, QPushButton#danger:disabled {{
    background: #EDE3D8;
    color: #B4A79B;
    border-color: #EAD9CA;
}}
QPushButton#ghost {{
    background: transparent;
    border: 1px solid transparent;
    color: {MUTED};
    min-height: 30px;
    padding: 4px 10px;
    font-size: 14px;
    font-weight: 600;
}}
QPushButton#ghost:hover {{
    background: {SOFT_ORANGE};
    color: {BROWN};
    border-color: {BORDER};
}}
QPushButton#nav {{
    background: transparent;
    color: {WHITE};
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 12px 14px;
    text-align: left;
    font-size: 16px;
    font-weight: 600;
    min-height: 46px;
}}
QPushButton#nav:hover {{
    background: #4A362A;
    border-color: #4A362A;
}}
QPushButton#nav:checked {{
    background: {ORANGE};
    border-color: {ORANGE};
    font-weight: 800;
}}
QPushButton#navSmall {{
    background: transparent;
    color: #E6D9CD;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 8px 14px;
    text-align: left;
    font-size: 14px;
    min-height: 36px;
}}
QPushButton#navSmall:hover {{
    background: #4A362A;
    color: {WHITE};
}}
QPushButton#navSmall:checked {{
    background: #5A4234;
    color: {WHITE};
    font-weight: 700;
}}
QPushButton#tile {{
    background: {WHITE};
    border: 1px solid {BORDER};
    border-radius: 14px;
    padding: 10px;
    min-height: 96px;
    font-size: 16px;
    font-weight: 700;
}}
QPushButton#tile:hover {{
    border: 2px solid {ORANGE};
    background: {SOFT_ORANGE};
}}
QPushButton#tileSoldOut {{
    background: #F0E7DE;
    color: {MUTED};
    border: 1px dashed {BORDER};
    min-height: 96px;
    font-weight: 600;
}}
QPushButton#tableFree {{
    background: {WHITE};
    border: 2px solid {GREEN};
    border-radius: 14px;
    min-height: 104px;
    font-size: 16px;
    font-weight: 700;
}}
QPushButton#tableBusy {{
    background: {SOFT_ORANGE};
    border: 2px solid {ORANGE};
    border-radius: 14px;
    min-height: 104px;
    font-size: 16px;
    font-weight: 700;
}}
QPushButton#tablePay {{
    background: {SOFT_BLUE};
    border: 2px solid {BLUE};
    border-radius: 14px;
    min-height: 104px;
    font-size: 16px;
    font-weight: 700;
}}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTextEdit, QPlainTextEdit {{
    background: {WHITE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px 10px;
    min-height: 34px;
    font-size: 17px;
    selection-background-color: {ORANGE};
    selection-color: {WHITE};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus {{
    border: 2px solid {BLUE};
}}
QLineEdit#bigInput, QDoubleSpinBox#bigInput {{
    font-size: 30px;
    font-weight: 800;
    min-height: 56px;
    padding: 6px 12px;
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox QAbstractItemView {{
    background: {WHITE};
    color: {BROWN};
    selection-background-color: {SOFT_ORANGE};
    selection-color: {BROWN};
    border: 1px solid {BORDER};
    padding: 4px;
    font-size: 16px;
}}

QTableWidget, QListWidget, QTreeWidget {{
    background: {WHITE};
    alternate-background-color: #FDF6EE;
    border: 1px solid {BORDER};
    border-radius: 12px;
    gridline-color: #F2E6D9;
    font-size: 16px;
}}
QHeaderView::section {{
    background: #F7EBDE;
    color: {BROWN};
    padding: 9px;
    border: none;
    border-bottom: 1px solid {BORDER};
    font-weight: 700;
    font-size: 15px;
}}
QTableWidget::item {{
    padding: 7px;
}}
QTableWidget::item:selected {{
    background: {SOFT_ORANGE};
    color: {BROWN};
}}

QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 14px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #D9C7B6;
    border-radius: 6px;
    min-height: 40px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 14px;
}}
QScrollBar::handle:horizontal {{
    background: #D9C7B6;
    border-radius: 6px;
    min-width: 40px;
}}

QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 12px;
    background: {WHITE};
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 11px 20px;
    font-size: 16px;
    font-weight: 600;
    border-bottom: 3px solid transparent;
}}
QTabBar::tab:selected {{
    color: {ORANGE};
    border-bottom: 3px solid {ORANGE};
}}

QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 12px;
    margin-top: 14px;
    padding: 14px;
    background: {WHITE};
    font-weight: 700;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {MUTED};
}}

QStatusBar {{
    background: {WHITE};
    color: {MUTED};
    border-top: 1px solid {BORDER};
}}
QToolTip {{
    background: {BROWN};
    color: {WHITE};
    border: none;
    padding: 6px;
}}
QMessageBox {{
    background: {CREAM};
}}
QCheckBox {{
    font-size: 16px;
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 22px;
    height: 22px;
    border: 1px solid {BORDER};
    border-radius: 5px;
    background: {WHITE};
}}
QCheckBox::indicator:checked {{
    background: {GREEN};
    border-color: {GREEN};
}}
"""


def apply_theme(app) -> None:
    app.setStyleSheet(STYLESHEET)
    try:
        from PySide6.QtGui import QFont

        app.setFont(QFont("Segoe UI", 11))
    except Exception:  # noqa: BLE001 - theme is cosmetic
        pass
