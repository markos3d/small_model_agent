"""SQLite atomic storage for completed sheets and immutable scorer provenance."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from smc.application.ports.human_scorer_provenance_storage import (
    ExistingHumanScorerProvenanceDocuments,
    HumanScorerProvenanceInvalidStoredEvidenceError,
)

_SHEET_TABLE = "user_prompt_only_completed_human_scoring_sheets"
_PROVENANCE_TABLE = "user_prompt_only_human_scorer_provenance"


class SQLiteHumanScorerProvenanceStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def create(
        self,
        run_id: str,
        completed_sheet_document_bytes: bytes,
        provenance_document_bytes: bytes,
    ) -> ExistingHumanScorerProvenanceDocuments | None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = self._documents(connection, run_id)
            if existing != (None, None):
                return existing
            connection.execute(
                f"INSERT INTO {_SHEET_TABLE}(run_id, document) VALUES (?, ?)",
                (run_id, completed_sheet_document_bytes),
            )
            connection.execute(
                f"INSERT INTO {_PROVENANCE_TABLE}(run_id, document) VALUES (?, ?)",
                (run_id, provenance_document_bytes),
            )
        return None

    def get(self, run_id: str) -> bytes | None:
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT document FROM {_PROVENANCE_TABLE} WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        return self._document_bytes(row[0])

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @classmethod
    def _documents(
        cls, connection: sqlite3.Connection, run_id: str
    ) -> ExistingHumanScorerProvenanceDocuments:
        sheet_row = connection.execute(
            f"SELECT document FROM {_SHEET_TABLE} WHERE run_id = ?", (run_id,)
        ).fetchone()
        provenance_row = connection.execute(
            f"SELECT document FROM {_PROVENANCE_TABLE} WHERE run_id = ?", (run_id,)
        ).fetchone()
        return (
            None if sheet_row is None else cls._document_bytes(sheet_row[0]),
            None if provenance_row is None else cls._document_bytes(provenance_row[0]),
        )

    @staticmethod
    def _document_bytes(value: object) -> bytes:
        if not isinstance(value, bytes):
            raise HumanScorerProvenanceInvalidStoredEvidenceError()
        return value
