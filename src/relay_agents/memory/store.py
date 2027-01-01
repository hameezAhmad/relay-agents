"""SQLite-backed long-term memory: run sessions and simple facts.

No vector database in v1. Keyword recall over a small facts table is
enough to prove the contract, and it keeps the demo dependency-free.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path


class MemoryStore:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                run_id TEXT PRIMARY KEY,
                prompt TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                source_run_id TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def record_session(self, run_id: str, prompt: str, status: str) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?)",
            (run_id, prompt, status, datetime.now(UTC).isoformat()),
        )
        self._conn.commit()

    def remember(self, key: str, value: str, source_run_id: str | None = None) -> None:
        self._conn.execute(
            "INSERT INTO facts (key, value, source_run_id, created_at) VALUES (?, ?, ?, ?)",
            (key, value, source_run_id, datetime.now(UTC).isoformat()),
        )
        self._conn.commit()

    def recall(self, keyword: str, limit: int = 5) -> list[tuple[str, str]]:
        rows = self._conn.execute(
            "SELECT key, value FROM facts WHERE key LIKE ? OR value LIKE ? "
            "ORDER BY id DESC LIMIT ?",
            (f"%{keyword}%", f"%{keyword}%", limit),
        ).fetchall()
        return [(str(key), str(value)) for key, value in rows]

    def close(self) -> None:
        self._conn.close()
