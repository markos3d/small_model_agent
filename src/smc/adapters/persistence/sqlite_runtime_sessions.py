"""Separate SQLite task storage; no writes to canonical benchmark or context lineages."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

from smc.application.runtime_sessions import RuntimeSession, requires_recovery_retention


class SQLiteRuntimeSessions:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve(strict=True)
        self._path = self._root / ".smc" / "runtime-sessions.db"

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        with closing(self._open()) as connection, connection:
            yield connection

    def _open(self) -> sqlite3.Connection:
        if self._path.is_symlink() or not self._path.resolve().is_relative_to(self._root):
            raise ValueError("invalid_session_store_path")
        connection = sqlite3.connect(self._path, timeout=5)
        connection.execute("PRAGMA busy_timeout = 5000")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            connection.close()
            raise ValueError("unsupported_session_schema")
        if version == 0:
            if connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                connection.close()
                raise ValueError("invalid_session_schema")
            connection.execute(
                "CREATE TABLE sessions (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, "
                "expires_at TEXT NOT NULL, document TEXT NOT NULL)"
            )
            connection.execute("PRAGMA user_version = 1")
            connection.commit()
        return connection

    def create(self, session: RuntimeSession) -> None:
        if session.revision != 1:
            raise ValueError("invalid_initial_revision")
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, ?)",
                (
                    session.id,
                    session.revision,
                    session.expires_at.isoformat(),
                    session.model_dump_json(),
                ),
            )

    def get(self, session_id: str) -> RuntimeSession | None:
        if not self._path.exists():
            return None
        with self._connect() as connection:
            row = connection.execute(
                "SELECT document FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        session = RuntimeSession.model_validate_json(row[0])
        if session.id != session_id:
            raise ValueError("invalid_stored_session")
        return session

    def list(self) -> tuple[RuntimeSession, ...]:
        if not self._path.exists():
            return ()
        with self._connect() as connection:
            rows = connection.execute("SELECT id, document FROM sessions ORDER BY id").fetchall()
        sessions = tuple(RuntimeSession.model_validate_json(row[1]) for row in rows)
        if any(session.id != row[0] for session, row in zip(sessions, rows, strict=True)):
            raise ValueError("invalid_stored_session")
        return sessions

    def update(self, session: RuntimeSession) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE sessions SET revision=?, expires_at=?, document=? "
                "WHERE id=? AND revision=?",
                (
                    session.revision,
                    session.expires_at.isoformat(),
                    session.model_dump_json(),
                    session.id,
                    session.revision - 1,
                ),
            )
            if cursor.rowcount != 1:
                raise ValueError("session_revision_conflict")

    def delete(self, session_id: str) -> None:
        if self._path.exists():
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT document FROM sessions WHERE id=?", (session_id,)
                ).fetchone()
                if row and requires_recovery_retention(RuntimeSession.model_validate_json(row[0])):
                    raise ValueError("patch_recovery_pending")
                connection.execute("DELETE FROM sessions WHERE id=?", (session_id,))

    def expire(self, now: datetime) -> int:
        if not self._path.exists():
            return 0
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute("SELECT id, revision, document FROM sessions").fetchall()
            expired = [
                (row[0], row[1])
                for row in rows
                if (session := RuntimeSession.model_validate_json(row[2])).expires_at <= now
                and not requires_recovery_retention(session)
            ]
            connection.executemany("DELETE FROM sessions WHERE id=? AND revision=?", expired)
        return len(expired)
