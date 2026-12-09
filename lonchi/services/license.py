"""Acceso del instalador y control de equipo.

No se muestra en la interfaz del negocio. Guarda el usuario maestro en un
archivo aparte de la base de datos, con la contraseña cifrada. Si el equipo
cambia (HWID distinto), el usuario personalizado se borra y regresa el de
fábrica.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import platform
import secrets
import uuid
from pathlib import Path

from lonchi.core.config import AppPaths
from lonchi.core.errors import ValidationError

MASTER_USER = "nato"
MASTER_PASSWORD = "1208"
ITERATIONS = 120_000
FILE_NAME = ".acceso.json"
REMEMBER_NAME = "sesion.json"
_XOR_KEY = b"lonchi-recordar-local"


def hash_secret(secret: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), bytes.fromhex(salt), ITERATIONS)
    return digest.hex(), salt


def check_secret(secret: str, stored_hash: str, salt: str) -> bool:
    candidate, _ = hash_secret(secret, salt)
    return hmac.compare_digest(candidate, stored_hash)


def validate_secret(secret: str) -> str:
    secret = (secret or "").strip()
    if not secret.isdigit() or not 4 <= len(secret) <= 6:
        raise ValidationError("La contraseña debe tener de 4 a 6 números.")
    return secret


def hardware_id() -> str:
    """Identify this computer. Used only to detect a different PC."""
    value = ""
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
            value = str(winreg.QueryValueEx(key, "MachineGuid")[0])
    except Exception:  # noqa: BLE001 - not Windows or no permission
        value = ""
    if not value:
        try:
            value = f"{platform.node()}|{uuid.getnode()}"
        except Exception:  # noqa: BLE001
            value = platform.node() or "lonchi"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


class MasterAccess:
    """Administrator access for the installer of the software."""

    def __init__(self, path: Path, hwid: str | None = None):
        self.path = Path(path)
        self.hwid = hwid or hardware_id()
        self._data = self._read()
        if not self._data.get("hwid") or self._data.get("hwid") != self.hwid:
            self._fresh()

    # --- Archivo ----------------------------------------------------------

    def _read(self) -> dict:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _fresh(self) -> None:
        digest, salt = hash_secret(MASTER_PASSWORD)
        self._data = {
            "hwid": self.hwid,
            "user": MASTER_USER,
            "salt": salt,
            "hash": digest,
        }
        self._write()

    # --- Uso --------------------------------------------------------------

    @property
    def user(self) -> str:
        return str(self._data.get("user") or MASTER_USER)

    def verify(self, password: str) -> bool:
        password = (password or "").strip()
        if not password:
            return False
        return check_secret(password, str(self._data.get("hash", "")), str(self._data.get("salt", "")))

    def change(self, user: str | None = None, password: str | None = None) -> None:
        if user is not None:
            name = user.strip()
            if len(name) < 3:
                raise ValidationError("El usuario maestro necesita al menos 3 letras.")
            self._data["user"] = name
        if password:
            digest, salt = hash_secret(validate_secret(password))
            self._data["hash"] = digest
            self._data["salt"] = salt
        self._write()


class RememberedLogin:
    """Saved user and password for the login window, kept on this computer."""

    def __init__(self, path: Path):
        self.path = Path(path)

    @staticmethod
    def _mask(data: bytes) -> bytes:
        return bytes(byte ^ _XOR_KEY[index % len(_XOR_KEY)] for index, byte in enumerate(data))

    def load(self) -> tuple[str, str] | None:
        try:
            raw = base64.b64decode(self.path.read_bytes())
            payload = json.loads(self._mask(raw).decode("utf-8"))
            user = str(payload.get("user", ""))
            password = str(payload.get("password", ""))
            return (user, password) if user and password else None
        except (OSError, ValueError, UnicodeDecodeError):
            return None

    def save(self, user: str, password: str) -> None:
        payload = json.dumps({"user": user, "password": password}).encode("utf-8")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_bytes(base64.b64encode(self._mask(payload)))
        except OSError:
            pass

    def clear(self) -> None:
        try:
            self.path.unlink()
        except OSError:
            pass


def wipe_installation(paths: AppPaths) -> None:
    """Delete the database and every saved setting. Keeps logs and master access."""
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(paths.db_file) + suffix)
        try:
            candidate.unlink()
        except OSError:
            pass
    for folder in (paths.photos, paths.tickets, paths.exports, paths.backups):
        try:
            for child in folder.iterdir():
                if child.is_file():
                    try:
                        child.unlink()
                    except OSError:
                        pass
        except OSError:
            pass
    try:
        (paths.data / REMEMBER_NAME).unlink()
    except OSError:
        pass
