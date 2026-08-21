"""Atomic SQLite storage for contextual completed sheets and provenance."""

import sqlite3
from pathlib import Path

from smc.application.ports.contextual_human_scoring_storage import (
    ContextualHumanScoringInvalidStoredEvidenceError,
    ExistingContextualHumanScoringDocuments,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import validate_contextual_human_scoring_baseline

_SHEETS = "contextual_completed_human_scoring_sheets"
_PROVENANCE = "contextual_human_scorer_provenance"


class SQLiteContextualHumanScoringStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def create(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
        completed_sheet_document_bytes: bytes,
        provenance_document_bytes: bytes,
    ) -> ExistingContextualHumanScoringDocuments | None:
        validate_contextual_human_scoring_baseline(baseline_identity)
        with sqlite3.connect(self._path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = self._documents(connection, baseline_identity, run_id)
            if existing != (None, None):
                return existing
            key = baseline_identity.value, run_id
            connection.execute(
                f"INSERT INTO {_SHEETS}(baseline_identity, run_id, document) VALUES (?, ?, ?)",
                (*key, completed_sheet_document_bytes),
            )
            connection.execute(
                f"INSERT INTO {_PROVENANCE}(baseline_identity, run_id, document) VALUES (?, ?, ?)",
                (*key, provenance_document_bytes),
            )
        return None

    def get(
        self, baseline_identity: BenchmarkBaselineIdentity, run_id: str
    ) -> ExistingContextualHumanScoringDocuments:
        validate_contextual_human_scoring_baseline(baseline_identity)
        with sqlite3.connect(self._path) as connection:
            return self._documents(connection, baseline_identity, run_id)

    @classmethod
    def _documents(
        cls,
        connection: sqlite3.Connection,
        baseline: BenchmarkBaselineIdentity,
        run_id: str,
    ) -> ExistingContextualHumanScoringDocuments:
        key = baseline.value, run_id
        sheet = connection.execute(
            f"SELECT document FROM {_SHEETS} WHERE baseline_identity = ? AND run_id = ?", key
        ).fetchone()
        provenance = connection.execute(
            f"SELECT document FROM {_PROVENANCE} WHERE baseline_identity = ? AND run_id = ?",
            key,
        ).fetchone()
        return (
            None if sheet is None else cls._bytes(sheet[0]),
            None if provenance is None else cls._bytes(provenance[0]),
        )

    @staticmethod
    def _bytes(value: object) -> bytes:
        if not isinstance(value, bytes):
            raise ContextualHumanScoringInvalidStoredEvidenceError()
        return value
