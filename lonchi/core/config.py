"""Rutas de la aplicación. Todo se guarda en la computadora del negocio."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    root: Path
    data: Path
    logs: Path
    backups: Path
    tickets: Path
    photos: Path
    exports: Path

    @property
    def db_file(self) -> Path:
        return self.data / "lonchi.db"

    def ensure(self) -> "AppPaths":
        for folder in (self.data, self.logs, self.backups, self.tickets, self.photos, self.exports):
            folder.mkdir(parents=True, exist_ok=True)
        return self


def build_paths(root: Path | str | None = None) -> AppPaths:
    """Return the folder layout. Set LONCHI_HOME to use a different folder."""
    base = Path(root) if root else Path(os.environ.get("LONCHI_HOME", Path(__file__).resolve().parents[2]))
    base = base.resolve()
    return AppPaths(
        root=base,
        data=base / "data",
        logs=base / "logs",
        backups=base / "backups",
        tickets=base / "tickets",
        photos=base / "photos",
        exports=base / "exports",
    ).ensure()
