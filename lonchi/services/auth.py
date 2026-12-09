"""Empleados, roles y acceso con usuario y contraseña."""

from __future__ import annotations

import hashlib
import hmac
import re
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
        raise ValidationError("La contraseña debe tener de 4 a 6 números.")
    return pin


def username_from(name: str) -> str:
    """Build a login name from the employee name: «Ana Pérez» -> «anaperez»."""
    ascii_name = (
        (name or "")
        .strip()
        .lower()
        .replace("á", "a")
        .replace("é", "e")
        .replace("í", "i")
        .replace("ó", "o")
        .replace("ú", "u")
        .replace("ñ", "n")
        .replace("ü", "u")
    )
    slug = re.sub(r"[^a-z0-9._-]", "", ascii_name.replace(" ", ""))
    return slug or "usuario"


def validate_username(username: str) -> str:
    username = (username or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", username):
        raise ValidationError("El usuario debe tener de 3 a 30 letras o números, sin espacios.")
    return username


class AuthService:
    def __init__(self, db):
        self.db = db
        self.staff = StaffRepo(db)

    def has_staff(self) -> bool:
        return self.staff.count_active() > 0

    def list_staff(self) -> list[Staff]:
        return [self._to_staff(row) for row in self.staff.list()]

    def create_staff(self, name: str, role: str, pin: str, username: str | None = None) -> int:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Escribe el nombre del empleado.")
        if role not in ROLE_LABELS:
            raise ValidationError("Elige un puesto: Dueño, Cajero o Cocina.")
        pin = validate_pin(pin)
        username = validate_username(username or username_from(name))
        base = username
        counter = 2
        while self.staff.by_username(base) is not None:
            base = f"{username}{counter}"
            counter += 1
        pin_hash, salt = hash_pin(pin)
        return self.staff.create(name, role, pin_hash, salt, base)

    def login(self, pin: str) -> Staff | None:
        """Find the employee with this password only."""
        pin = (pin or "").strip()
        if not pin.isdigit():
            return None
        for row in self.staff.active_with_pin():
            if check_pin(pin, row["pin_hash"], row["pin_salt"]):
                return self._to_staff(row)
        return None

    def login_user(self, username: str, pin: str) -> Staff | None:
        """Find the employee with this user name and password."""
        username = (username or "").strip()
        pin = (pin or "").strip()
        if not username or not pin:
            return None
        row = self.staff.by_username(username)
        if row is None or not check_pin(pin, row["pin_hash"], row["pin_salt"]):
            return None
        return self._to_staff(row)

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

    def delete(self, staff_id: int) -> None:
        if self.staff.count_active() <= 1:
            raise ValidationError("Debe quedar al menos un usuario. Agrega otro antes de borrar este.")
        try:
            self.staff.get(staff_id)
        except KeyError as exc:
            raise NotFoundError("No encontramos a ese usuario.") from exc
        self.staff.delete(staff_id)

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
        return Staff(
            id=int(row["id"]),
            name=row["name"],
            role=row["role"],
            active=bool(row["active"]),
            username=str(row["username"] or ""),
        )
