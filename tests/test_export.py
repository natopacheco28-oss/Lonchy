import zipfile

import pytest

from lonchi.services.export import write_pdf, write_xlsx


def test_xlsx_is_valid_workbook(tmp_path):
    path = write_xlsx(
        tmp_path / "reporte.xlsx",
        {"Resumen": [["Concepto", "Importe"], ["Ventas", 125000], ["Gastos", 30000]]},
    )
    assert path.exists()
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert "xl/workbook.xml" in names
        assert "xl/worksheets/sheet1.xml" in names
        sheet = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "Ventas" in sheet
    assert "125000" in sheet


def test_xlsx_needs_data(tmp_path):
    from lonchi.core.errors import LonchiError

    with pytest.raises(LonchiError):
        write_xlsx(tmp_path / "vacio.xlsx", {})


def test_pdf_has_header(tmp_path):
    pytest.importorskip("PySide6")
    path = write_pdf(
        tmp_path / "corte.pdf",
        "Corte de caja",
        "9 de diciembre de 2026",
        [("Resumen", [("Fondo inicial", "$500.00"), ("Esperado", "$1,230.00")])],
    )
    assert path.exists()
    assert path.stat().st_size > 500
    assert path.read_bytes().startswith(b"%PDF")
