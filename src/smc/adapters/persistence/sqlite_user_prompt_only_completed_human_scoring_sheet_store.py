"""SQLite raw-document store for immutable completed human scoring sheets."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from smc.adapters.persistence.sqlite_migrations import apply_packaged_migrations
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
)
from smc.application.ports.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError,
)

_MIGRATIONS_PACKAGE = "smc.adapters.persistence.benchmark_migrations"
_TABLE = "user_prompt_only_completed_human_scoring_sheets"


class SQLiteUserPromptOnlyCompletedHumanScoringSheetStore:
    """Hold one exact accepted completed-sheet document per stored suite run."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            apply_packaged_migrations(
                connection,
                package=_MIGRATIONS_PACKAGE,
                schema_version=BENCHMARK_TRACE_SCHEMA_VERSION,
            )

    def create(self, run_id: str, document_bytes: bytes) -> bytes | None:
        with self._connect() as connection:
            try:
                connection.execute(
                    f"INSERT INTO {_TABLE}(run_id, document) VALUES (?, ?)",
                    (run_id, document_bytes),
                )
            except sqlite3.IntegrityError:
                stored_bytes = self._stored_document_bytes(connection, run_id)
                if stored_bytes is None:
                    raise
                return stored_bytes
        return None

    def get(self, run_id: str) -> bytes | None:
        with self._connect() as connection:
            return self._stored_document_bytes(connection, run_id)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _stored_document_bytes(connection: sqlite3.Connection, run_id: str) -> bytes | None:
        row = connection.execute(
            f"SELECT document FROM {_TABLE} WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        stored = row[0]
        if not isinstance(stored, bytes):
            raise UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError()
        return stored
