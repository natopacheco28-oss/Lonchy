"""Tickets y comandas ESC/POS para impresoras de 58 mm y 80 mm.

Se genera el texto y los bytes ESC/POS. Para mandar a la impresora se usa
Windows (win32print). Si no está disponible, el ticket se guarda en disco y se
avisa al usuario. No se simula una impresión que no ocurrió.
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

from lonchi.core.errors import LonchiError, ValidationError
from lonchi.core.formats import format_datetime, format_time
from lonchi.core.money import fmt
from lonchi.core.models import ORDER_KINDS, PAYMENT_METHODS, BusinessInfo

ESC = b"\x1b"
GS = b"\x1d"
CODEPAGE_850 = ESC + b"\x74\x02"  # ESC t 2: PC850, safe for Spanish accents


def _wrap(text: str, width: int) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            while len(word) > width:
                lines.append(word[:width])
                word = word[width:]
            current = word
    if current:
        lines.append(current)
    return lines


def center(text: str, width: int) -> str:
    return str(text).center(width)[:width]


def money_row(label: str, amount_cents: int, width: int) -> str:
    label = str(label)
    amount = fmt(amount_cents)
    space = width - len(label) - len(amount)
    if space < 1:
        label = label[: max(1, width - len(amount) - 1)]
        space = max(1, width - len(label) - len(amount))
    return label + " " * space + amount


def item_rows(name: str, qty: int, unit_cents: int, width: int, notes: str = "") -> list[str]:
    total = qty * unit_cents
    head = f"{qty} x {name}"
    amount = fmt(total)
    space = width - len(amount) - 1
    if len(head) <= space:
        rows = [head.ljust(space) + " " + amount]
    else:
        rows = _wrap(head, width)
        rows = [row.ljust(width) for row in rows[:-1]] + [rows[-1].ljust(space) + " " + amount]
    if notes:
        rows.extend("  " + row for row in _wrap(notes, width - 2))
    return rows


def ticket_text(
    business: BusinessInfo,
    order: dict,
    items: Sequence[dict],
    payments: Sequence[dict],
    subtotal_cents: int,
    tip_cents: int,
    total_cents: int,
    change_cents: int = 0,
    width: int | None = None,
) -> str:
    width = width or business.ticket_width
    lines: list[str] = [center(business.name.upper(), width)]
    for part in (business.address, business.phone):
        if part:
            lines.extend(center(row, width) for row in _wrap(part, width))
    lines.append("=" * width)
    kind = ORDER_KINDS.get(order.get("kind", "mostrador"), "Mostrador")
    when = format_datetime(order.get("closed_at") or datetime.now())
    lines.append(f"Ticket #{order.get('id', 0)}  {when}")
    label = kind
    if order.get("table_name"):
        label = f"{kind} {order['table_name']}"
    lines.append(label)
    if order.get("customer_name"):
        lines.append(f"Cliente: {order['customer_name']}")
    if order.get("address"):
        lines.extend(_wrap("Domicilio: " + order["address"], width))
    lines.append("-" * width)
    for item in items:
        lines.extend(item_rows(item["name"], int(item["qty"]), int(item["unit_price_cents"]), width, item.get("notes", "")))
    lines.append("-" * width)
    lines.append(money_row("Subtotal", subtotal_cents, width))
    if tip_cents:
        lines.append(money_row("Propina", tip_cents, width))
    lines.append(money_row("TOTAL", total_cents, width))
    lines.append("-" * width)
    for payment in payments:
        name = PAYMENT_METHODS.get(payment.get("method", ""), payment.get("method", ""))
        if payment.get("method") == "efectivo" and payment.get("received_cents") is not None:
            lines.append(money_row("Recibido " + name, int(payment["received_cents"]), width))
        else:
            lines.append(money_row("Pagado " + name, int(payment.get("amount_cents", 0)), width))
    if change_cents:
        lines.append(money_row("CAMBIO", change_cents, width))
    lines.append("=" * width)
    if business.footer:
        lines.extend(center(row, width) for row in _wrap(business.footer, width))
    lines.append("")
    lines.append("")
    return "\n".join(line[:width].ljust(width) if line else "" for line in lines)


def comanda_text(business: BusinessInfo, order: dict, items: Sequence[dict], width: int | None = None) -> str:
    width = width or (32 if business.printer_width_mm <= 58 else 48)
    kind = ORDER_KINDS.get(order.get("kind", "mostrador"), "Mostrador")
    title = "COMANDA"
    lines = [center(title, width), "=" * width, f"Cuenta #{order.get('id', 0)}  {kind}"]
    if order.get("table_name"):
        lines.append(f"Mesa: {order['table_name']}")
    if order.get("customer_name"):
        lines.append(f"Cliente: {order['customer_name']}")
    lines.append(f"Hora: {format_time(datetime.now())}")
    lines.append("-" * width)
    for item in items:
        lines.append(f"{int(item['qty'])} x {item['name']}".ljust(width))
        if item.get("notes"):
            lines.extend("   " + row for row in _wrap(item["notes"], width - 3))
    lines.append("-" * width)
    lines.append(center("Preparar con cuidado", width))
    lines.append("")
    return "\n".join(line[:width].ljust(width) if line else "" for line in lines)


class EscPos:
    """Minimal ESC/POS builder for 58 and 80 mm thermal printers."""

    def __init__(self, width_mm: int = 80):
        self.width_mm = 58 if width_mm <= 58 else 80
        self._data = bytearray()
        self.reset()

    def reset(self) -> "EscPos":
        self._data += ESC + b"@"
        self._data += CODEPAGE_850
        return self

    def raw(self, data: bytes) -> "EscPos":
        self._data += data
        return self

    def align(self, where: str = "left") -> "EscPos":
        code = {"left": 0, "center": 1, "right": 2}.get(where)
        if code is None:
            raise ValidationError("Alineación no válida para la impresora.")
        self._data += ESC + b"a" + bytes([code])
        return self

    def bold(self, on: bool = True) -> "EscPos":
        self._data += ESC + b"E" + bytes([1 if on else 0])
        return self

    def double(self, on: bool = True) -> "EscPos":
        self._data += GS + b"!" + bytes([0x11 if on else 0x00])
        return self

    def text(self, value: str) -> "EscPos":
        for line in str(value).split("\n"):
            try:
                self._data += line.encode("cp850", errors="replace")
            except Exception:  # pragma: no cover - cp850 always maps
                self._data += line.encode("ascii", errors="replace")
            self._data += b"\n"
        return self

    def feed(self, lines: int = 3) -> "EscPos":
        self._data += b"\n" * max(0, lines)
        return self

    def cut(self, partial: bool = True) -> "EscPos":
        self._data += GS + b"V" + bytes([1 if partial else 0])
        return self

    def bytes(self) -> bytes:
        return bytes(self._data)


def build_ticket(business: BusinessInfo, order: dict, items, payments, subtotal_cents, tip_cents, total_cents, change_cents: int = 0) -> bytes:
    text = ticket_text(business, order, items, payments, subtotal_cents, tip_cents, total_cents, change_cents)
    printer = EscPos(business.printer_width_mm)
    printer.feed(1).text(text).cut()
    return printer.bytes()


def build_comanda(business: BusinessInfo, order: dict, items) -> bytes:
    text = comanda_text(business, order, items)
    printer = EscPos(business.printer_width_mm)
    printer.feed(1).text(text).cut()
    return printer.bytes()


class TicketPrinter:
    """Save ticket files and (optionally) send them to a Windows printer."""

    def __init__(self, tickets_dir: Path):
        self.tickets_dir = Path(tickets_dir)
        self.tickets_dir.mkdir(parents=True, exist_ok=True)
        self.log = logging.getLogger("lonchi.printing")

    def save(self, data: bytes, name: str) -> Path:
        safe = "".join(char for char in name if char.isalnum() or char in "-_") or "ticket"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = self.tickets_dir / f"{safe}-{stamp}.bin"
        path.write_bytes(data)
        self.log.info("Ticket guardado en %s", path)
        return path

    def printers(self) -> list[str]:
        """Todas las impresoras instaladas en Windows (locales y de red)."""
        names = self._printers_pywin32() or self._printers_ctypes()
        return sorted({name for name in names if name}, key=str.lower)

    @staticmethod
    def _printers_pywin32() -> list[str]:
        try:
            import win32print  # type: ignore
        except Exception:  # noqa: BLE001
            return []
        try:
            return [str(printer[2]) for printer in win32print.EnumPrinters(6)]
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def _printers_ctypes() -> list[str]:
        """Lee la lista de impresoras con la API de Windows, sin paquetes extra."""
        if not sys.platform.startswith("win"):
            return []
        try:
            import ctypes
            from ctypes import wintypes

            winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)

            class PrinterInfo4(ctypes.Structure):
                _fields_ = [
                    ("pPrinterName", wintypes.LPWSTR),
                    ("pServerName", wintypes.LPWSTR),
                    ("Attributes", wintypes.DWORD),
                ]

            flags = 0x00000002 | 0x00000004  # locales + de red
            needed = wintypes.DWORD(0)
            returned = wintypes.DWORD(0)
            winspool.EnumPrintersW(
                flags, None, 4, None, 0, ctypes.byref(needed), ctypes.byref(returned)
            )
            if needed.value <= 0:
                return []
            buffer = ctypes.create_string_buffer(needed.value)
            ok = winspool.EnumPrintersW(
                flags,
                None,
                4,
                buffer,
                needed.value,
                ctypes.byref(needed),
                ctypes.byref(returned),
            )
            if not ok:
                return []
            array = ctypes.cast(buffer, ctypes.POINTER(PrinterInfo4))
            return [array[index].pPrinterName for index in range(returned.value)]
        except Exception:  # noqa: BLE001 - sin impresoras se sigue pudiendo vender
            return []

    @staticmethod
    def default_printer() -> str:
        """Nombre de la impresora predeterminada de Windows, si hay."""
        if not sys.platform.startswith("win"):
            return ""
        try:
            import ctypes
            from ctypes import wintypes

            winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)
            size = wintypes.DWORD(0)
            winspool.GetDefaultPrinterW(None, ctypes.byref(size))
            if size.value <= 0:
                return ""
            buffer = ctypes.create_unicode_buffer(size.value)
            if not winspool.GetDefaultPrinterW(buffer, ctypes.byref(size)):
                return ""
            return buffer.value or ""
        except Exception:  # noqa: BLE001
            return ""

    def send_raw(self, data: bytes, printer_name: str) -> str:
        """Send bytes to a Windows printer using the Windows API (no extra packages)."""
        if not sys.platform.startswith("win"):
            raise LonchiError(
                "Esta función solo funciona en Windows."
            )
        name = (printer_name or "").strip() or self.default_printer()
        if not name:
            raise LonchiError("No se encontró una impresora en Windows.")
        try:
            import ctypes
            from ctypes import wintypes

            winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)

            class DocInfo1(ctypes.Structure):
                _fields_ = [
                    ("pDocName", wintypes.LPWSTR),
                    ("pOutputFile", wintypes.LPWSTR),
                    ("pDatatype", wintypes.LPWSTR),
                ]

            handle = wintypes.HANDLE()
            if not winspool.OpenPrinterW(name, ctypes.byref(handle), None):
                raise LonchiError("No se pudo abrir la impresora. Revisa que esté instalada.")
            try:
                doc = DocInfo1("LONCHI", None, "RAW")
                job = winspool.StartDocPrinterW(handle, 1, ctypes.byref(doc))
                if not job:
                    raise LonchiError("La impresora no aceptó el trabajo.")
                try:
                    if not winspool.StartPagePrinter(handle):
                        raise LonchiError("La impresora no aceptó la página.")
                    written = wintypes.DWORD(0)
                    buffer = ctypes.create_string_buffer(data) if data else None
                    ok = winspool.WritePrinter(handle, buffer, len(data), ctypes.byref(written))
                    if not ok or written.value != len(data):
                        raise LonchiError("No se pudo enviar todo el ticket a la impresora.")
                    winspool.EndPagePrinter(handle)
                finally:
                    winspool.EndDocPrinter(handle)
            finally:
                winspool.ClosePrinter(handle)
        except LonchiError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise LonchiError("La impresora no respondió. Revisa que esté prendida y conectada.") from exc
        self.log.info("Ticket enviado a impresora %s", name)
        return f"Ticket enviado a {name}."
