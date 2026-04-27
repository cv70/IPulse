"""SQLite database connection and migrations."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from ipulse.utils.logging import get_logger

logger = get_logger("database")


class Database:
    """SQLite database connection manager with automatic migrations."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None

    def connect(self) -> sqlite3.Connection:
        """Get a database connection with row factory."""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
        return self._conn

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def initialize(self) -> None:
        """Run schema migrations to set up the database."""
        schema_path = Path(__file__).parent / "schema.sql"
        schema = schema_path.read_text()
        conn = self.connect()
        conn.executescript(schema)
        conn.commit()
        logger.info(f"Database initialized at {self.db_path}")

    def execute(
        self, query: str, params: tuple[Any, ...] = ()
    ) -> sqlite3.Cursor:
        """Execute a query and return the cursor."""
        conn = self.connect()
        return conn.execute(query, params)

    def executescript(self, script: str) -> None:
        """Execute a multi-statement script."""
        conn = self.connect()
        conn.executescript(script)
        conn.commit()

    def commit(self) -> None:
        """Commit the current transaction."""
        if self._conn:
            self._conn.commit()

    def __enter__(self) -> Database:
        self.connect()
        return self

    def __exit__(self, *args: Any) -> None:
        self.commit()
        self.close()
