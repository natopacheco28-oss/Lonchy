"""Modelos y catálogos fijos del negocio."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

# --- Roles y permisos -------------------------------------------------------

PERMISSIONS: dict[str, set[str]] = {
    "dueno": {"pos", "tables", "kitchen", "orders", "menu", "cash", "credit", "inventory", "expenses", "reports", "staff", "backups"},
    "cajero": {"pos", "tables", "kitchen", "orders", "cash", "credit", "expenses", "reports"},
    "cocina": {"kitchen"},
}

ROLE_LABELS = {"dueno": "Dueño", "cajero": "Cajero", "cocina": "Cocina"}

PERMISSION_LABELS = {
    "pos": "Vender",
    "tables": "Mesas",
    "kitchen": "Cocina",
    "orders": "Pedidos",
    "menu": "Platillos y menú",
    "cash": "Caja",
    "credit": "Fiado",
    "inventory": "Inventario",
    "expenses": "Gastos",
    "reports": "Reportes",
    "staff": "Empleados",
    "backups": "Respaldos",
}


def permissions_for(role: str) -> set[str]:
    return PERMISSIONS.get(role, set())


# --- Tipos de pedido, pago y comanda ---------------------------------------

ORDER_KINDS = {"mostrador": "Mostrador", "llevar": "Para llevar", "domicilio": "A domicilio", "mesa": "Mesa"}
PAYMENT_METHODS = {"efectivo": "Efectivo", "tarjeta": "Tarjeta", "transferencia": "Transferencia", "fiado": "Fiado"}
KITCHEN_STATUS = {"pendiente": "Pendiente", "preparando": "Preparando", "lista": "Lista", "entregada": "Entregada"}
TABLE_STATUS = {"libre": "Libre", "ocupada": "Ocupada", "por_cobrar": "Por cobrar"}


@dataclass
class Staff:
    id: int
    name: str
    role: str
    active: bool = True
    username: str = ""

    @property
    def allowed(self) -> set[str]:
        return permissions_for(self.role)

    def can(self, permission: str) -> bool:
        return permission in self.allowed


@dataclass
class OrderLine:
    product_id: int | None
    name: str
    qty: int
    unit_price_cents: int
    notes: str = ""
    kitchen_status: str = "pendiente"

    @property
    def total_cents(self) -> int:
        return self.qty * self.unit_price_cents


@dataclass
class PaymentLine:
    method: str
    amount_cents: int
    reference: str = ""

    def __post_init__(self) -> None:
        if self.method not in PAYMENT_METHODS:
            raise ValueError("Forma de pago desconocida")
        if self.amount_cents < 0:
            raise ValueError("El importe no puede ser negativo")


@dataclass(frozen=True)
class BusinessInfo:
    name: str
    address: str = ""
    phone: str = ""
    footer: str = "¡Gracias por su visita!"
    printer_width_mm: int = 80

    @property
    def ticket_width(self) -> int:
        return 32 if self.printer_width_mm <= 58 else 48


def today_iso() -> str:
    return date.today().isoformat()
