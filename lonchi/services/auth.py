"""Empleados, roles y PIN. No hay contraseña maestra ni puerta trasera."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from lonchi.core.errors import NotFoundError, PermissionDenied, ValidationError
from lonchi.core.models import ROLE_LABELS, Staff, permissions_for
from lonchi.data.repos import StaffRepo

PIN_ITERATIONS = 120_000


def hash_pin(pin: str, salt: str | None = None) -> tuple[str, str]:
    """Return (hash, salt) for a PIN. Salt is random when not given."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), bytes.fromhex(salt), PIN_ITERATIONS)
    return digest.hex(), salt


def check_pin(pin: str, stored_hash: str, salt: str) -> bool:
    candidate, _ = hash_pin(pin, salt)
    return hmac.compare_digest(candidate, stored_hash)


def validate_pin(pin: str) -> str:
    pin = (pin or "").strip()
    if not pin.isdigit() or not 4 <= len(pin) <= 6:
        raise ValidationError("El PIN debe tener de 4 a 6 números.")
    return pin


class AuthService:
    def __init__(self, db):
        self.db = db
        self.staff = StaffRepo(db)

    def has_staff(self) -> bool:
        return self.staff.count_active() > 0

    def list_staff(self) -> list[Staff]:
        return [self._to_staff(row) for row in self.staff.list()]

    def create_staff(self, name: str, role: str, pin: str) -> int:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Escribe el nombre del empleado.")
        if role not in ROLE_LABELS:
            raise ValidationError("Elige un puesto: Dueño, Cajero o Cocina.")
        pin = validate_pin(pin)
        pin_hash, salt = hash_pin(pin)
        return self.staff.create(name, role, pin_hash, salt)

    def login(self, pin: str) -> Staff | None:
        """Find the employee with this PIN. No PIN bypass exists."""
        pin = (pin or "").strip()
        if not pin.isdigit():
            return None
        for row in self.staff.active_with_pin():
            if check_pin(pin, row["pin_hash"], row["pin_salt"]):
                return self._to_staff(row)
        return None

    def change_pin(self, staff_id: int, new_pin: str) -> None:
        new_pin = validate_pin(new_pin)
        pin_hash, salt = hash_pin(new_pin)
        try:
            self.staff.get(staff_id)
        except KeyError as exc:
            raise NotFoundError("No encontramos a ese empleado.") from exc
        self.staff.set_pin(staff_id, pin_hash, salt)

    def set_active(self, staff_id: int, active: bool) -> None:
        if not active and self.staff.count_active() <= 1:
            raise ValidationError("Debe quedar al menos un empleado activo.")
        self.staff.set_active(staff_id, active)

    def set_role(self, staff_id: int, role: str) -> None:
        if role not in ROLE_LABELS:
            raise ValidationError("Elige un puesto válido.")
        self.staff.set_role(staff_id, role)

    def rename(self, staff_id: int, name: str) -> None:
        if not (name or "").strip():
            raise ValidationError("Escribe el nombre del empleado.")
        self.staff.rename(staff_id, name.strip())

    @staticmethod
    def can(staff: Staff | None, permission: str) -> bool:
        """Before the first employee exists the app runs in setup mode."""
        if staff is None:
            return True
        return permission in permissions_for(staff.role)

    @staticmethod
    def require(staff: Staff | None, permission: str) -> None:
        if not AuthService.can(staff, permission):
            raise PermissionDenied("No tienes permiso para esta sección. Pide ayuda al dueño.")

    @staticmethod
    def _to_staff(row) -> Staff:
        return Staff(id=int(row["id"]), name=row["name"], role=row["role"], active=bool(row["active"]))
