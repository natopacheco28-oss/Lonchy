"""Respaldos comprimidos y restauración verificada."""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from lonchi import __version__
from lonchi.core.errors import BackupError
from lonchi.data.db import Database
from lonchi.data.migrations import current_version


class BackupService:
    def __init__(self, db: Database, backups_dir: Path, app_version: str = __version__):
        self.db = db
        self.backups_dir = Path(backups_dir)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self.app_version = app_version
        self.log = logging.getLogger("lonchi.backup")

    def create(self, label: str = "manual") -> dict:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_label = "".join(char for char in label if char.isalnum() or char in "-_") or "manual"
        archive = self.backups_dir / f"lonchi-{stamp}-{safe_label}.zip"
        temp_dir = Path(tempfile.mkdtemp(prefix="lonchi-backup-"))
        try:
            temp_db = temp_dir / "lonchi.db"
            self.db.backup_to(temp_db)
            info = {
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "label": label,
                "schema_version": current_version(self.db),
                "app_version": self.app_version,
                "size_bytes": temp_db.stat().st_size,
            }
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.write(temp_db, "lonchi.db")
                zf.writestr("info.json", json.dumps(info, ensure_ascii=False, indent=2))
        except Exception as exc:  # noqa: BLE001
            raise BackupError("No se pudo crear el respaldo. Revisa el espacio libre del disco.") from exc
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
        self.log.info("Respaldo creado %s", archive)
        return {"path": str(archive), "name": archive.name, "created_at": datetime.now().isoformat(timespec="seconds")}

    def list_backups(self) -> list[dict]:
        entries: list[dict] = []
        for archive in sorted(self.backups_dir.glob("lonchi-*.zip"), reverse=True):
            info: dict = {}
            try:
                with zipfile.ZipFile(archive) as zf:
                    if "info.json" in zf.namelist():
                        info = json.loads(zf.read("info.json").decode("utf-8"))
            except Exception:  # noqa: BLE001 - a broken backup must still be listed
                info = {"label": "dañado"}
            entries.append(
                {
                    "path": str(archive),
                    "name": archive.name,
                    "size_bytes": archive.stat().st_size,
                    "created_at": info.get("created_at", ""),
                    "label": info.get("label", ""),
                    "schema_version": info.get("schema_version", ""),
                }
            )
        entries.sort(key=lambda item: item["name"], reverse=True)
        return entries

    def last_backup_at(self) -> str:
        backups = self.list_backups()
        if not backups:
            return ""
        return backups[0].get("created_at") or ""

    def auto_backup_if_needed(self, hours: int = 12) -> dict | None:
        last = self.last_backup_at()
        if last:
            try:
                age = datetime.now() - datetime.fromisoformat(last)
                if age.total_seconds() < hours * 3600:
                    return None
            except ValueError:
                pass
        return self.create("automatico")

    def restore(self, archive_path: Path | str) -> dict:
        """Restore a backup. Keeps a safety copy of the current database."""
        archive_path = Path(archive_path)
        if not archive_path.exists():
            raise BackupError("No encontramos ese respaldo.")
        temp_dir = Path(tempfile.mkdtemp(prefix="lonchi-restore-"))
        try:
            try:
                with zipfile.ZipFile(archive_path) as zf:
                    if "lonchi.db" not in zf.namelist():
                        raise BackupError("Ese respaldo no tiene la base de datos de LONCHI.")
                    zf.extract("lonchi.db", temp_dir)
            except zipfile.BadZipFile as exc:
                raise BackupError("Ese respaldo está dañado. Elige otro archivo.") from exc
            restored = temp_dir / "lonchi.db"
            check = Database(restored)
            if not check.integrity_ok():
                raise BackupError("El respaldo está dañado y no se puede usar.")
            tables = check.scalar("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN ('orders','products','cash_sessions')")
            if int(tables or 0) < 3:
                raise BackupError("Ese archivo no parece un respaldo de LONCHI.")
            safety = None
            if Path(self.db.path).exists():
                safety_path = self.backups_dir / f"antes-de-restaurar-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
                self.db.backup_to(safety_path)
                safety = str(safety_path)
            for suffix in ("-wal", "-shm"):
                sidecar = Path(str(self.db.path) + suffix)
                if sidecar.exists():
                    sidecar.unlink()
            shutil.copyfile(restored, self.db.path)
            self.log.warning("Base restaurada desde %s", archive_path)
            return {"restored": str(self.db.path), "safety": safety, "source": str(archive_path)}
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def prune(self, keep: int = 60) -> int:
        backups = self.list_backups()
        removed = 0
        for entry in backups[keep:]:
            try:
                Path(entry["path"]).unlink()
                removed += 1
            except OSError:
                continue
        return removed
