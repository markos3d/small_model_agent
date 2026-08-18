"""Production SQLite document store for immutable user-prompt-only trace sets."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from smc.adapters.persistence.sqlite_migrations import apply_packaged_migrations
from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.application.ports.user_prompt_only_trace_set_storage import (
    UserPromptOnlyTraceSetInvalidStoredEvidenceError,
)
from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)

BENCHMARK_TRACE_SCHEMA_VERSION = 2
_MIGRATIONS_PACKAGE = "smc.adapters.persistence.benchmark_migrations"


class SQLiteUserPromptOnlyTraceSetStore:
    """Hold exactly one immutable canonical trace-set document per run ID.

    The stored value is the exact ``canonical_user_prompt_only_trace_set_json``
    version 1 byte sequence; the adapter issues only inserts and single-row
    reads against ``user_prompt_only_trace_sets``.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._serializer = DeterministicUserPromptOnlyTraceSetJsonSerializer()
        self._decoder = DeterministicUserPromptOnlyTraceSetJsonDecoder()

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
        run_id: str,
        trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyTraceSet | None:
        document_bytes = self._serialized_document_bytes(trace_set)
        with sqlite3.connect(self._path) as connection:
            try:
                connection.execute(
                    "INSERT INTO user_prompt_only_trace_sets(run_id, document) VALUES (?, ?)",
                    (run_id, document_bytes),
                )
            except sqlite3.IntegrityError:
                stored_bytes = self._stored_document_bytes(connection, run_id)
                if stored_bytes is None:
                    raise
                if stored_bytes == document_bytes:
                    return trace_set
                return self._decoded_stored_trace_set(stored_bytes, run_id)
        return None

    def get(self, run_id: str) -> UserPromptOnlyTraceSet | None:
        with sqlite3.connect(self._path) as connection:
            stored_bytes = self._stored_document_bytes(connection, run_id)
        if stored_bytes is None:
            return None
        return self._decoded_stored_trace_set(stored_bytes, run_id)

    def _serialized_document_bytes(self, trace_set: UserPromptOnlyTraceSet) -> bytes:
        document = self._serializer.serialize(trace_set)
        if not isinstance(document, UserPromptOnlyTraceSetJsonDocument):
            raise RuntimeError("supplied trace set has no canonical JSON representation")
        return document.text.encode(document.encoding)

    @staticmethod
    def _stored_document_bytes(connection: sqlite3.Connection, run_id: str) -> bytes | None:
        row = connection.execute(
            "SELECT document FROM user_prompt_only_trace_sets WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        stored = row[0]
        if not isinstance(stored, bytes):
            raise UserPromptOnlyTraceSetInvalidStoredEvidenceError()
        return stored

    def _decoded_stored_trace_set(
        self,
        stored_bytes: bytes,
        run_id: str,
    ) -> UserPromptOnlyTraceSet:
        decoded = self._decoder.decode(stored_bytes)
        if not isinstance(decoded, UserPromptOnlyTraceSetJsonDecodingSuccess):
            raise UserPromptOnlyTraceSetInvalidStoredEvidenceError()
        if decoded.trace_set.run_id != run_id:
            raise UserPromptOnlyTraceSetInvalidStoredEvidenceError()
        return decoded.trace_set
