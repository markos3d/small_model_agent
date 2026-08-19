"""SQLite byte-document store for the three contextual trace-set identities."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from smc.adapters.persistence.sqlite_migrations import apply_packaged_migrations
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
)
from smc.application.ports.contextual_trace_set_document_storage import (
    ContextualTraceSetInvalidStoredEvidenceError,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_trace_storage import validate_contextual_storage_baseline

_MIGRATIONS_PACKAGE = "smc.adapters.persistence.benchmark_migrations"
_TABLE_BY_BASELINE = {
    BenchmarkBaselineIdentity.AGENTS_MD: "agents_md_trace_sets",
    BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES: ("manually_selected_files_trace_sets"),
    BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET: "smc_context_packet_trace_sets",
}


class SQLiteContextualTraceSetDocumentStore:
    """Insert and read exact bytes through one closed baseline-to-table mapping."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._path) as connection:
            apply_packaged_migrations(
                connection,
                package=_MIGRATIONS_PACKAGE,
                schema_version=BENCHMARK_TRACE_SCHEMA_VERSION,
            )

    def create(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
        document_bytes: bytes,
    ) -> bytes | None:
        table = _table_name(baseline_identity)
        with sqlite3.connect(self._path) as connection:
            try:
                connection.execute(
                    f"INSERT INTO {table}(run_id, document) VALUES (?, ?)",
                    (run_id, document_bytes),
                )
            except sqlite3.IntegrityError:
                stored = self._stored_document_bytes(connection, table, run_id)
                if stored is None:
                    raise
                return stored
        return None

    def get(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
    ) -> bytes | None:
        table = _table_name(baseline_identity)
        with sqlite3.connect(self._path) as connection:
            return self._stored_document_bytes(connection, table, run_id)

    @staticmethod
    def _stored_document_bytes(
        connection: sqlite3.Connection,
        table: str,
        run_id: str,
    ) -> bytes | None:
        row = connection.execute(
            f"SELECT document FROM {table} WHERE run_id = ?", (run_id,)
        ).fetchone()
        if row is None:
            return None
        stored = row[0]
        if not isinstance(stored, bytes):
            raise ContextualTraceSetInvalidStoredEvidenceError()
        return stored


def _table_name(baseline: BenchmarkBaselineIdentity) -> str:
    validate_contextual_storage_baseline(baseline)
    return _TABLE_BY_BASELINE[baseline]
