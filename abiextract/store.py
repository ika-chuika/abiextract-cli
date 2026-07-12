"""SQLite persistence for extracted selector rows."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    signature TEXT NOT NULL,
    hash TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (kind, signature)
)
"""

UPSERT = (
    "INSERT INTO entries (kind, name, signature, hash, source) VALUES (?, ?, ?, ?, ?) "
    "ON CONFLICT(kind, signature) DO UPDATE SET name=excluded.name, "
    "hash=excluded.hash, source=excluded.source"
)


class SelectorStore:
    """Thin wrapper around a sqlite3 database of selector rows."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def __enter__(self) -> "SelectorStore":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        self._conn.close()

    def save(self, records: Iterable[dict[str, Any]], source: str = "") -> int:
        rows = [(row["kind"], row["name"], row["signature"], row["hash"], source) for row in records]
        with self._conn:
            self._conn.executemany(UPSERT, rows)
        return len(rows)

    def all(self) -> list[dict[str, Any]]:
        cursor = self._conn.execute("SELECT kind, name, signature, hash, source FROM entries ORDER BY kind, signature")
        keys = ("kind", "name", "signature", "hash", "source")
        return [dict(zip(keys, row)) for row in cursor.fetchall()]

    def count(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0])

    def clear(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM entries")
