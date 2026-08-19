import sqlite3
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity


def _store(tmp_path: Path) -> SQLiteContextualTraceSetDocumentStore:
    store = SQLiteContextualTraceSetDocumentStore(tmp_path / "benchmark/traces.db")
    store.initialize()
    return store


def test_schema_v4_adds_three_closed_immutable_document_tables(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.initialize()
    path = tmp_path / "benchmark/traces.db"

    with sqlite3.connect(path) as connection:
        versions = connection.execute(
            "SELECT version FROM schema_version ORDER BY version"
        ).fetchall()
        assert [row[0] for row in versions] == list(range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 1))
        for table in (
            "agents_md_trace_sets",
            "manually_selected_files_trace_sets",
            "smc_context_packet_trace_sets",
        ):
            sql = connection.execute(
                "SELECT sql FROM sqlite_master WHERE name = ?", (table,)
            ).fetchone()[0]
            columns = connection.execute(f"PRAGMA table_info({table})").fetchall()
            assert "STRICT" in sql
            assert "WITHOUT ROWID" in sql
            assert [(column[1], column[2]) for column in columns] == [
                ("run_id", "TEXT"),
                ("document", "BLOB"),
            ]


@pytest.mark.parametrize(
    "baseline",
    (
        BenchmarkBaselineIdentity.AGENTS_MD,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    ),
)
def test_create_and_get_preserve_exact_bytes_per_baseline_namespace(
    tmp_path: Path, baseline: BenchmarkBaselineIdentity
) -> None:
    store = _store(tmp_path)
    document = f'{baseline.value}:{{"exact":true}}\n'.encode()

    assert store.get(baseline, "shared-run") is None
    assert store.create(baseline, "shared-run", document) is None
    assert store.create(baseline, "shared-run", b"different\n") == document
    assert store.get(baseline, "shared-run") == document


def test_same_run_id_is_independent_across_contextual_baselines(tmp_path: Path) -> None:
    store = _store(tmp_path)
    for baseline in (
        BenchmarkBaselineIdentity.AGENTS_MD,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    ):
        assert store.create(baseline, "comparison-run", baseline.value.encode()) is None

    assert {
        store.get(baseline, "comparison-run")
        for baseline in (
            BenchmarkBaselineIdentity.AGENTS_MD,
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
            BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        )
    } == {b"agents_md", b"manually_selected_files", b"smc_context_packet"}


def test_rejects_user_prompt_only_and_propagates_operational_failures(
    tmp_path: Path,
) -> None:
    store = SQLiteContextualTraceSetDocumentStore(tmp_path / "absent/traces.db")
    with pytest.raises(ValueError, match="baseline B, C, or D"):
        store.get(BenchmarkBaselineIdentity.USER_PROMPT_ONLY, "run-1")
    with pytest.raises(sqlite3.OperationalError):
        store.get(BenchmarkBaselineIdentity.AGENTS_MD, "run-1")
