"""Exportación a Excel (.xlsx) y PDF sin dependencias externas.

El .xlsx se escribe con la librería estándar (zip + XML). El PDF usa QPdfWriter
de PySide6, que ya es parte del proyecto.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from lonchi.core.errors import LonchiError


# --------------------------------------------------------------------------
# Excel
# --------------------------------------------------------------------------


def _column_name(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def _cell_xml(col: int, row: int, value) -> str:
    ref = f"{_column_name(col)}{row}"
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return f'<c r="{ref}" t="b"><v>{1 if value else 0}</v></c>'
    if isinstance(value, (int, float)):
        return f'<c r="{ref}"><v>{value}</v></c>'
    text = escape(str(value))
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def _sheet_xml(rows: list[list]) -> str:
    body: list[str] = []
    for row_index, row in enumerate(rows, start=1):
        cells = "".join(_cell_xml(col_index, row_index, value) for col_index, value in enumerate(row))
        body.append(f'<row r="{row_index}">{cells}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData>" + "".join(body) + "</sheetData></worksheet>"
    )


def write_xlsx(path: Path | str, sheets: dict[str, list[list]]) -> Path:
    """Write a real .xlsx file. Each key of `sheets` is a sheet name."""
    path = Path(path)
    if not sheets:
        raise LonchiError("No hay datos para exportar.")
    names = list(sheets.keys())
    path.parent.mkdir(parents=True, exist_ok=True)
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for index in range(1, len(names) + 1)
        )
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + "".join(
            f'<sheet name="{escape(name[:31])}" sheetId="{index}" r:id="rId{index}"/>'
            for index, name in enumerate(names, start=1)
        )
        + "</sheets></workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{index}.xml"/>'
            for index in range(1, len(names) + 1)
        )
        + "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        for index, name in enumerate(names, start=1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", _sheet_xml(sheets[name]))
    return path


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------


_QT_APP = None


def _ensure_qt():
    """Return the running Qt application, creating a hidden one when needed.

    The reference is kept in a module global: if the application object is
    garbage collected, Qt aborts the process on the next use.
    """
    global _QT_APP
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        _QT_APP = QApplication([])
        app = _QT_APP
    return app


def write_pdf(
    path: Path | str,
    title: str,
    subtitle: str = "",
    sections: list[tuple[str, list[list]]] | None = None,
    footer: str = "LONCHI",
) -> Path:
    """Write a simple printable PDF report. `sections` = [(heading, rows)]."""
    path = Path(path)
    sections = sections or []
    _ensure_qt()
    from PySide6.QtCore import QMarginsF, Qt
    from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPainter, QPdfWriter

    path.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter)
    writer.setTitle(title)
    writer.setResolution(300)

    painter = QPainter(writer)
    if not painter.isActive():
        raise LonchiError("No se pudo crear el PDF. Cierra el archivo si está abierto.")
    try:
        metrics = painter.device().logicalDpiY() or 300
        def px(points: float) -> int:
            return int(points * metrics / 72)

        margin = px(10)
        page_width = writer.width()
        page_height = writer.height()
        y = margin + px(6)

        title_font = QFont("Segoe UI", 18)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.drawText(margin, y, page_width - 2 * margin, px(30), Qt.AlignmentFlag.AlignLeft, title)
        y += px(34)

        body_font = QFont("Segoe UI", 10)
        painter.setFont(body_font)
        if subtitle:
            painter.drawText(margin, y, page_width - 2 * margin, px(18), Qt.AlignmentFlag.AlignLeft, subtitle)
            y += px(22)

        for heading, rows in sections:
            if y > page_height - margin - px(40):
                writer.newPage()
                y = margin + px(6)
            heading_font = QFont("Segoe UI", 12)
            heading_font.setBold(True)
            painter.setFont(heading_font)
            painter.drawText(margin, y, page_width - 2 * margin, px(20), Qt.AlignmentFlag.AlignLeft, heading)
            y += px(24)
            painter.setFont(body_font)
            for row in rows:
                if y > page_height - margin - px(20):
                    writer.newPage()
                    y = margin + px(6)
                    painter.setFont(body_font)
                x = margin
                widths = [0.55, 0.45] if len(row) == 2 else None
                for index, value in enumerate(row):
                    cell_width = int((page_width - 2 * margin) * (widths[index] if widths else 1 / max(1, len(row))))
                    text = str(value)
                    painter.drawText(x, y, cell_width, px(18), Qt.AlignmentFlag.AlignLeft, text[:120])
                    x += cell_width
                y += px(18)
            y += px(12)

        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(margin, page_height - margin, page_width - 2 * margin, px(14), Qt.AlignmentFlag.AlignCenter, footer)
    finally:
        painter.end()
    return path
