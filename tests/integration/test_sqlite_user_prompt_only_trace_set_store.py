import sqlite3
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.application.ports.user_prompt_only_trace_set_storage import (
    UserPromptOnlyTraceSetInvalidStoredEvidenceError,
)
from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _canonical_bytes(trace_set: UserPromptOnlyTraceSet) -> bytes:
    document = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, UserPromptOnlyTraceSetJsonDocument)
    return document.text.encode(document.encoding)


def _decoded_copy(document_bytes: bytes) -> UserPromptOnlyTraceSet:
    decoded = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(document_bytes)
    assert isinstance(decoded, UserPromptOnlyTraceSetJsonDecodingSuccess)
    return decoded.trace_set


def _variant_trace_set(run_id: str) -> UserPromptOnlyTraceSet:
    text = _canonical_bytes(_trace_set(run_id)).decode("utf-8")
    variant_text = text.replace("Result for", "Divergent result for")
    assert variant_text != text
    return _decoded_copy(variant_text.encode("utf-8"))


def _initialized_store(tmp_path: Path) -> SQLiteUserPromptOnlyTraceSetStore:
    store = SQLiteUserPromptOnlyTraceSetStore(tmp_path / "benchmark" / "traces.db")
    store.initialize()
    return store


def _insert_document(tmp_path: Path, run_id: str, document: bytes) -> None:
    with sqlite3.connect(tmp_path / "benchmark" / "traces.db") as connection:
        connection.execute(
            "INSERT INTO user_prompt_only_trace_sets(run_id, document) VALUES (?, ?)",
            (run_id, document),
        )


def test_initialize_is_idempotent_and_applies_the_benchmark_lineage(tmp_path: Path) -> None:
    store = _initialized_store(tmp_path)
    store.initialize()

    with sqlite3.connect(tmp_path / "benchmark" / "traces.db") as connection:
        versions = connection.execute("SELECT version FROM schema_version ORDER BY version")
        assert [row[0] for row in versions] == list(range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 1))
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        ).fetchall()
        assert [row[0] for row in tables] == [
            "agents_md_trace_sets",
            "contextual_completed_human_scoring_sheets",
            "contextual_human_scorer_provenance",
            "manually_selected_files_trace_sets",
            "schema_version",
            "smc_context_packet_trace_sets",
            "user_prompt_only_completed_human_scoring_sheets",
            "user_prompt_only_human_scorer_provenance",
            "user_prompt_only_trace_sets",
        ]
        table_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'user_prompt_only_trace_sets'"
        ).fetchone()[0]
        assert "STRICT" in table_sql
        assert "WITHOUT ROWID" in table_sql
        columns = connection.execute("PRAGMA table_info(user_prompt_only_trace_sets)").fetchall()
        assert [(column[1], column[2]) for column in columns] == [
            ("run_id", "TEXT"),
            ("document", "BLOB"),
        ]


def test_initialize_rejects_newer_and_non_contiguous_database_versions(tmp_path: Path) -> None:
    newer_path = tmp_path / "newer.db"
    with sqlite3.connect(newer_path) as connection:
        connection.execute(
            "CREATE TABLE schema_version ("
            "version INTEGER PRIMARY KEY,"
            " applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        for version in range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 2):
            connection.execute("INSERT INTO schema_version(version) VALUES (?)", (version,))
    with pytest.raises(RuntimeError, match="newer than supported"):
        SQLiteUserPromptOnlyTraceSetStore(newer_path).initialize()

    gapped_path = tmp_path / "gapped.db"
    with sqlite3.connect(gapped_path) as connection:
        connection.execute(
            "CREATE TABLE schema_version ("
            "version INTEGER PRIMARY KEY,"
            " applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute("INSERT INTO schema_version(version) VALUES (2)")
    with pytest.raises(RuntimeError, match="non-contiguous schema versions"):
        SQLiteUserPromptOnlyTraceSetStore(gapped_path).initialize()


def test_create_inserts_the_exact_canonical_bytes_and_returns_none(tmp_path: Path) -> None:
    store = _initialized_store(tmp_path)
    trace_set = _trace_set()

    assert store.create(trace_set.run_id, trace_set) is None

    with sqlite3.connect(tmp_path / "benchmark" / "traces.db") as connection:
        rows = connection.execute(
            "SELECT run_id, document FROM user_prompt_only_trace_sets"
        ).fetchall()
    assert len(rows) == 1
    assert rows[0][0] == trace_set.run_id
    assert rows[0][1] == _canonical_bytes(trace_set)


def test_create_judges_byte_equal_content_idempotent_with_the_supplied_object(
    tmp_path: Path,
) -> None:
    store = _initialized_store(tmp_path)
    trace_set = _trace_set()
    assert store.create(trace_set.run_id, trace_set) is None

    repeated = store.create(trace_set.run_id, trace_set)
    byte_equal_copy = _decoded_copy(_canonical_bytes(trace_set))
    assert byte_equal_copy is not trace_set
    copied = store.create(trace_set.run_id, byte_equal_copy)

    assert repeated is trace_set
    assert copied is byte_equal_copy


def test_create_conflict_returns_the_decoded_stored_set_without_replacement(
    tmp_path: Path,
) -> None:
    store = _initialized_store(tmp_path)
    trace_set = _trace_set()
    assert store.create(trace_set.run_id, trace_set) is None
    variant = _variant_trace_set(trace_set.run_id)

    conflicting = store.create(trace_set.run_id, variant)

    assert conflicting is not None
    assert conflicting is not variant
    assert conflicting == trace_set
    validate_canonical_user_prompt_only_trace_set(conflicting)
    with sqlite3.connect(tmp_path / "benchmark" / "traces.db") as connection:
        stored = connection.execute(
            "SELECT document FROM user_prompt_only_trace_sets WHERE run_id = ?",
            (trace_set.run_id,),
        ).fetchone()[0]
    assert stored == _canonical_bytes(trace_set)


def test_get_decodes_stored_documents_and_returns_none_for_absence(tmp_path: Path) -> None:
    store = _initialized_store(tmp_path)
    trace_set = _trace_set()

    assert store.get(trace_set.run_id) is None
    assert store.create(trace_set.run_id, trace_set) is None
    loaded = store.get(trace_set.run_id)

    assert loaded is not None
    assert loaded == trace_set
    assert loaded.run_id == trace_set.run_id
    validate_canonical_user_prompt_only_trace_set(loaded)


def test_undecodable_stored_documents_raise_the_marker_on_every_read_path(
    tmp_path: Path,
) -> None:
    store = _initialized_store(tmp_path)
    _insert_document(tmp_path, "corrupt-run", b"not a canonical trace-set document\n")

    with pytest.raises(UserPromptOnlyTraceSetInvalidStoredEvidenceError):
        store.get("corrupt-run")
    with pytest.raises(UserPromptOnlyTraceSetInvalidStoredEvidenceError):
        store.create("corrupt-run", _trace_set("corrupt-run"))


def test_run_id_mismatched_stored_documents_raise_the_marker_on_every_read_path(
    tmp_path: Path,
) -> None:
    store = _initialized_store(tmp_path)
    foreign_bytes = _canonical_bytes(_trace_set("different-run"))
    _insert_document(tmp_path, "requested-run", foreign_bytes)

    with pytest.raises(UserPromptOnlyTraceSetInvalidStoredEvidenceError):
        store.get("requested-run")
    with pytest.raises(UserPromptOnlyTraceSetInvalidStoredEvidenceError):
        store.create("requested-run", _trace_set("requested-run"))


def test_operational_failures_propagate_as_ordinary_exceptions(tmp_path: Path) -> None:
    store = SQLiteUserPromptOnlyTraceSetStore(tmp_path / "absent" / "traces.db")
    trace_set = _trace_set()

    with pytest.raises(sqlite3.OperationalError):
        store.get(trace_set.run_id)
    with pytest.raises(sqlite3.OperationalError):
        store.create(trace_set.run_id, trace_set)
