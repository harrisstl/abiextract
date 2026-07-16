"""SQLite cache for extracted selectors and event topics."""

from __future__ import annotations

import sqlite3
from pathlib import Path

__all__ = ["AbiStore", "SCHEMA"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    kind      TEXT NOT NULL,
    name      TEXT NOT NULL,
    signature TEXT NOT NULL,
    hash      TEXT NOT NULL,
    source    TEXT NOT NULL,
    PRIMARY KEY (kind, signature, source)
);
"""

COLUMNS = ("kind", "name", "signature", "hash")


class AbiStore:
    """Context manager around a sqlite file holding ABI rows."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._conn: sqlite3.Connection | None = None

    def __enter__(self) -> "AbiStore":
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(SCHEMA)
        return self

    def __exit__(self, *exc_info) -> bool:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
        return False

    def save(self, rows: list[dict], source: str) -> int:
        payload = [
            (row["kind"], row["name"], row["signature"], row["hash"], source)
            for row in rows
        ]
        self._conn.executemany(
            "INSERT OR REPLACE INTO entries (kind, name, signature, hash, source)"
            " VALUES (?, ?, ?, ?, ?)",
            payload,
        )
        self._conn.commit()
        return len(payload)

    def load(self, kind: str | None = None) -> list[dict]:
        query = "SELECT kind, name, signature, hash FROM entries"
        params: tuple[str, ...] = ()
        if kind:
            query += " WHERE kind = ?"
            params = (kind,)
        query += " ORDER BY signature"
        return [dict(zip(COLUMNS, row)) for row in self._conn.execute(query, params)]
