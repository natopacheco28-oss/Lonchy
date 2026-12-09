from lonchi.core.models import BusinessInfo
from lonchi.services.printing import (
    EscPos,
    build_comanda,
    build_ticket,
    center,
    comanda_text,
    item_rows,
    money_row,
    ticket_text,
)


def sample_order():
    return {"id": 7, "kind": "mesa", "table_name": "Mesa 3", "customer_name": "Ana", "closed_at": "2026-12-09 14:30:00"}


def sample_items():
    return [
        {"name": "Tacos al pastor", "qty": 2, "unit_price_cents": 1800, "notes": "Sin cebolla"},
        {"name": "Agua fresca de horchata", "qty": 1, "unit_price_cents": 2200, "notes": ""},
    ]


def sample_payments():
    return [{"method": "efectivo", "amount_cents": 6000, "received_cents": 10000, "change_cents": 4000}]


def test_80mm_ticket_has_totals_and_change():
    text = ticket_text(BusinessInfo("Lonchería Doña Mari"), sample_order(), sample_items(), sample_payments(), 5800, 200, 6000, 4000)
    assert "TOTAL" in text
    assert "$60.00" in text
    assert "CAMBIO" in text
    assert "$40.00" in text
    assert "Sin cebolla" in text
    assert all(len(line) <= 48 for line in text.splitlines())


def test_58mm_ticket_fits_width():
    business = BusinessInfo("Lonchería", printer_width_mm=58)
    text = ticket_text(business, sample_order(), sample_items(), sample_payments(), 5800, 0, 5800, 2000)
    assert all(len(line) <= 32 for line in text.splitlines())


def test_money_row_aligns_right():
    row = money_row("TOTAL", 12345, 32)
    assert len(row) == 32
    assert row.endswith("$123.45")
    assert len(money_row("Un concepto con nombre muy largo para el ancho", 100, 32)) == 32


def test_center_and_item_rows():
    assert len(center("Hola", 32)) == 32
    rows = item_rows("Comida corrida", 2, 8500, 32)
    assert rows[0].endswith("$170.00")


def test_escpos_bytes_have_init_and_cut():
    data = build_ticket(BusinessInfo("Lonchería"), sample_order(), sample_items(), sample_payments(), 5800, 0, 5800, 0)
    assert data.startswith(b"\x1b@")
    assert data.endswith(b"\x1dV\x01")
    assert b"COMANDA" not in data


def test_escpos_accents_use_cp850():
    printer = EscPos(80)
    printer.align("center").bold(True).double(True).text("Lonchería").feed(2).cut()
    data = printer.bytes()
    assert "Lonchería".encode("cp850") in data
    assert b"\x1d!\x11" in data


def test_comanda_has_no_prices():
    text = comanda_text(BusinessInfo("Lonchería"), sample_order(), sample_items())
    assert "COMANDA" in text
    assert "Mesa 3" in text
    assert "$" not in text
    assert all(len(line) <= 48 for line in text.splitlines())


def test_comanda_bytes_builds():
    data = build_comanda(BusinessInfo("Lonchería"), sample_order(), sample_items())
    assert "COMANDA".encode("cp850") in data
