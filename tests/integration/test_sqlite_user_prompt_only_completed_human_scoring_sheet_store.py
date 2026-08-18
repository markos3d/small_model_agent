from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
    SQLiteUserPromptOnlyTraceSetStore,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _stores(
    tmp_path: Path,
) -> tuple[SQLiteUserPromptOnlyTraceSetStore, SQLiteUserPromptOnlyCompletedHumanScoringSheetStore]:
    path = tmp_path / "benchmark" / "traces.db"
    trace_store = SQLiteUserPromptOnlyTraceSetStore(path)
    completed_store = SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(path)
    trace_store.initialize()
    completed_store.initialize()
    return trace_store, completed_store


def test_initialize_applies_version_2_strict_blob_table_and_foreign_key(tmp_path: Path) -> None:
    _, completed_store = _stores(tmp_path)
    completed_store.initialize()
    path = tmp_path / "benchmark" / "traces.db"

    with sqlite3.connect(path) as connection:
        versions = connection.execute("SELECT version FROM schema_version ORDER BY version")
        table_sql = connection.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE name = 'user_prompt_only_completed_human_scoring_sheets'"
        ).fetchone()[0]
        columns = connection.execute(
            "PRAGMA table_info(user_prompt_only_completed_human_scoring_sheets)"
        ).fetchall()
        foreign_keys = connection.execute(
            "PRAGMA foreign_key_list(user_prompt_only_completed_human_scoring_sheets)"
        ).fetchall()

    assert [row[0] for row in versions] == list(range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 1))
    assert "STRICT" in table_sql
    assert "WITHOUT ROWID" in table_sql
    assert [(column[1], column[2]) for column in columns] == [
        ("run_id", "TEXT"),
        ("document", "BLOB"),
    ]
    assert len(foreign_keys) == 1
    assert foreign_keys[0][2:7] == (
        "user_prompt_only_trace_sets",
        "run_id",
        "run_id",
        "RESTRICT",
        "RESTRICT",
    )


def test_create_requires_owner_and_preserves_exact_bytes_immutably(tmp_path: Path) -> None:
    trace_store, completed_store = _stores(tmp_path)
    trace_set = _trace_set()
    first = _completed_sheet(trace_set)
    conflicting = _completed_sheet(trace_set, offset=1)

    with pytest.raises(sqlite3.IntegrityError):
        completed_store.create(trace_set.run_id, first.document_bytes)
    assert trace_store.create(trace_set.run_id, trace_set) is None

    assert completed_store.create(trace_set.run_id, first.document_bytes) is None
    assert completed_store.create(trace_set.run_id, first.document_bytes) == first.document_bytes
    assert (
        completed_store.create(trace_set.run_id, conflicting.document_bytes) == first.document_bytes
    )
    assert completed_store.get(trace_set.run_id) == first.document_bytes


def test_foreign_key_restricts_removing_the_owning_trace_row(tmp_path: Path) -> None:
    trace_store, completed_store = _stores(tmp_path)
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    assert trace_store.create(trace_set.run_id, trace_set) is None
    assert completed_store.create(trace_set.run_id, completed.document_bytes) is None

    with sqlite3.connect(tmp_path / "benchmark" / "traces.db") as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "DELETE FROM user_prompt_only_trace_sets WHERE run_id = ?",
                (trace_set.run_id,),
            )


def test_absence_and_operational_failure_remain_distinct(tmp_path: Path) -> None:
    _, completed_store = _stores(tmp_path)
    assert completed_store.get("missing-run") is None

    absent_store = SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(
        tmp_path / "absent" / "traces.db"
    )
    with pytest.raises(sqlite3.OperationalError):
        absent_store.get("missing-run")
