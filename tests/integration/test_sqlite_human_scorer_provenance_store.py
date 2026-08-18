from __future__ import annotations

import sqlite3
from pathlib import Path

from smc.adapters.persistence.sqlite_human_scorer_provenance_store import (
    SQLiteHumanScorerProvenanceStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.domain.human_scorer_provenance import create_human_scorer_provenance
from tests.unit.test_human_scorer_provenance import _principal
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import _completed_sheet
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_version_3_table_is_packaged_strict_and_run_owned(tmp_path: Path) -> None:
    path = tmp_path / "benchmark.db"
    SQLiteUserPromptOnlyTraceSetStore(path).initialize()

    with sqlite3.connect(path) as connection:
        versions = connection.execute("SELECT version FROM schema_version ORDER BY version")
        sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'user_prompt_only_human_scorer_provenance'"
        ).fetchone()[0]
        foreign_keys = connection.execute(
            "PRAGMA foreign_key_list(user_prompt_only_human_scorer_provenance)"
        ).fetchall()

    assert [row[0] for row in versions] == list(range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 1))
    assert "STRICT" in sql and "WITHOUT ROWID" in sql
    assert foreign_keys[0][2:7] == (
        "user_prompt_only_completed_human_scoring_sheets",
        "run_id",
        "run_id",
        "RESTRICT",
        "RESTRICT",
    )


def test_joint_create_is_atomic_idempotent_and_refuses_unattributed_sheet(tmp_path: Path) -> None:
    path = tmp_path / "benchmark.db"
    traces = SQLiteUserPromptOnlyTraceSetStore(path)
    traces.initialize()
    joint = SQLiteHumanScorerProvenanceStore(path)
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    provenance = create_human_scorer_provenance(trace_set.run_id, _principal())
    assert traces.create(trace_set.run_id, trace_set) is None

    assert (
        joint.create(trace_set.run_id, completed.document_bytes, provenance.document_bytes) is None
    )
    assert joint.create(trace_set.run_id, completed.document_bytes, provenance.document_bytes) == (
        completed.document_bytes,
        provenance.document_bytes,
    )

    second_path = tmp_path / "unattributed.db"
    second_traces = SQLiteUserPromptOnlyTraceSetStore(second_path)
    second_traces.initialize()
    assert second_traces.create(trace_set.run_id, trace_set) is None
    second_completed = SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(second_path)
    assert second_completed.create(trace_set.run_id, completed.document_bytes) is None
    second_joint = SQLiteHumanScorerProvenanceStore(second_path)
    assert second_joint.create(
        trace_set.run_id, completed.document_bytes, provenance.document_bytes
    ) == (completed.document_bytes, None)
    assert second_joint.get(trace_set.run_id) is None


def test_second_insert_failure_rolls_back_completed_sheet_creation(tmp_path: Path) -> None:
    path = tmp_path / "benchmark.db"
    traces = SQLiteUserPromptOnlyTraceSetStore(path)
    traces.initialize()
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    assert traces.create(trace_set.run_id, trace_set) is None
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TRIGGER reject_provenance BEFORE INSERT ON "
            "user_prompt_only_human_scorer_provenance BEGIN SELECT RAISE(ABORT, 'reject'); END"
        )
    provenance = create_human_scorer_provenance(trace_set.run_id, _principal())

    try:
        SQLiteHumanScorerProvenanceStore(path).create(
            trace_set.run_id, completed.document_bytes, provenance.document_bytes
        )
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("trigger must reject provenance insertion")

    assert SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(path).get(trace_set.run_id) is None
