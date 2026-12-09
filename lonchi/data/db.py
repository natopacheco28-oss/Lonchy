"""Conexión SQLite: WAL, transacciones y respaldo en caliente."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class Database:
    """Small wrapper around SQLite. One connection per transaction.

    Transactions can be nested: the inner calls join the outer one, so several
    repositories take part in one atomic operation.
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._local = threading.local()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=8000")
        return connection

    def _active(self) -> sqlite3.Connection | None:
        return getattr(self._local, "connection", None)

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        """Write transaction. Commits on success, rolls back on any error."""
        active = self._active()
        if active is not None:
            yield active
            return
        connection = self.connect()
        self._local.connection = connection
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            self._local.connection = None
            connection.close()

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        active = self._active()
        if active is not None:
            yield active
            return
        connection = self.connect()
        try:
            yield connection
        finally:
            connection.close()

    def scalar(self, sql: str, params: tuple = ()) -> int | float | str | None:
        with self.read() as connection:
            row = connection.execute(sql, params).fetchone()
        return None if row is None else row[0]

    def integrity_ok(self) -> bool:
        with self.read() as connection:
            row = connection.execute("PRAGMA integrity_check").fetchone()
        return bool(row) and row[0] == "ok"

    def backup_to(self, destination: Path | str) -> Path:
        """Consistent copy of the database, safe while the app is running."""
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = self.connect()
        target = sqlite3.connect(destination)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        return destination

    def close(self) -> None:
        """Reserved for symmetry. Connections are short lived and already closed."""
