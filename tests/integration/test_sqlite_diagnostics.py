import sqlite3
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_artifact_index import (
    SCHEMA_VERSION,
    SQLiteArtifactIndex,
)
from smc.adapters.persistence.sqlite_diagnostics import SQLiteDiagnosticProbe
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.dto import DiagnosticConfiguration, DiagnosticStatus


def _configuration(database: Path) -> DiagnosticConfiguration:
    return DiagnosticConfiguration(
        project_root=database.parent.parent,
        sqlite_path=database,
        benchmark_traces_path=database.parent / "benchmark-traces.db",
        stacks=("angular",),
        max_file_size_bytes=2 * 1024 * 1024,
        allow_internal_symlinks=True,
    )


def _initialize_both(database: Path) -> None:
    SQLiteArtifactIndex(database).initialize()
    SQLiteUserPromptOnlyTraceSetStore(database.parent / "benchmark-traces.db").initialize()


def _named_check(database: Path, name: str) -> tuple[DiagnosticStatus, str]:
    checks = SQLiteDiagnosticProbe().inspect(_configuration(database))
    check = next(item for item in checks if item.name == name)
    return check.status, check.message


def _schema_check(database: Path) -> tuple[DiagnosticStatus, str]:
    return _named_check(database, "sqlite-schema")


def _benchmark_schema_check(database: Path) -> tuple[DiagnosticStatus, str]:
    return _named_check(database, "benchmark-traces-schema")


def test_sqlite_runtime_fresh_initialization_and_current_schema(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    _initialize_both(database)

    checks = SQLiteDiagnosticProbe().inspect(_configuration(database))

    assert [check.name for check in checks] == [
        "sqlite-runtime",
        "sqlite-initialization",
        "sqlite-schema",
        "benchmark-traces-initialization",
        "benchmark-traces-schema",
    ]
    assert all(check.status is DiagnosticStatus.PASSED for check in checks)
    assert f"version {SCHEMA_VERSION}" in checks[2].message
    assert f"version {BENCHMARK_TRACE_SCHEMA_VERSION}" in checks[-1].message


def test_newer_schema_is_rejected_without_modification(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    SQLiteArtifactIndex(database).initialize()
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO schema_version(version) VALUES (?)",
            (SCHEMA_VERSION + 1,),
        )
    before = database.read_bytes()

    status, message = _schema_check(database)

    assert status is DiagnosticStatus.FAILED
    assert "newer than supported" in message
    assert database.read_bytes() == before


def test_non_contiguous_schema_is_rejected(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    SQLiteArtifactIndex(database).initialize()
    with sqlite3.connect(database) as connection:
        connection.execute("DELETE FROM schema_version WHERE version = 2")

    status, message = _schema_check(database)

    assert status is DiagnosticStatus.FAILED
    assert "non-contiguous" in message


@pytest.mark.parametrize("malformation", ["missing-version-table", "empty-version-table"])
def test_malformed_schema_is_rejected(tmp_path: Path, malformation: str) -> None:
    database = tmp_path / ".smc/smc.db"
    database.parent.mkdir()
    with sqlite3.connect(database) as connection:
        if malformation == "empty-version-table":
            connection.execute("CREATE TABLE schema_version(version INTEGER PRIMARY KEY)")

    status, message = _schema_check(database)

    assert status is DiagnosticStatus.FAILED
    assert "schema_version" in message


def test_missing_configured_database_fails_actionably(tmp_path: Path) -> None:
    database = tmp_path / ".smc/missing.db"
    database.parent.mkdir()

    checks = SQLiteDiagnosticProbe().inspect(_configuration(database))
    failure = next(check for check in checks if check.name == "sqlite-schema")

    assert failure.status is DiagnosticStatus.FAILED
    assert failure.corrective_action


def test_missing_benchmark_trace_database_fails_toward_init(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    SQLiteArtifactIndex(database).initialize()

    checks = SQLiteDiagnosticProbe().inspect(_configuration(database))
    failure = next(check for check in checks if check.name == "benchmark-traces-schema")

    assert failure.status is DiagnosticStatus.FAILED
    assert "does not exist" in failure.message
    assert failure.corrective_action
    assert "smc init" in failure.corrective_action


def test_newer_benchmark_schema_is_rejected_without_modification(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    _initialize_both(database)
    benchmark_database = database.parent / "benchmark-traces.db"
    with sqlite3.connect(benchmark_database) as connection:
        connection.execute(
            "INSERT INTO schema_version(version) VALUES (?)",
            (BENCHMARK_TRACE_SCHEMA_VERSION + 1,),
        )
    before = benchmark_database.read_bytes()

    status, message = _benchmark_schema_check(database)

    assert status is DiagnosticStatus.FAILED
    assert "newer than supported" in message
    assert benchmark_database.read_bytes() == before


def test_benchmark_schema_missing_expected_table_is_rejected(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    database.parent.mkdir()
    benchmark_database = database.parent / "benchmark-traces.db"
    with sqlite3.connect(benchmark_database) as connection:
        connection.execute("CREATE TABLE schema_version(version INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO schema_version(version) VALUES (1)")
        connection.execute("INSERT INTO schema_version(version) VALUES (2)")
        connection.execute("INSERT INTO schema_version(version) VALUES (3)")
        connection.execute("INSERT INTO schema_version(version) VALUES (4)")
        connection.execute("INSERT INTO schema_version(version) VALUES (5)")

    status, message = _benchmark_schema_check(database)

    assert status is DiagnosticStatus.FAILED
    assert "missing tables:" in message
    assert "user_prompt_only_completed_human_scoring_sheets" in message
    assert "user_prompt_only_trace_sets" in message
    assert "agents_md_trace_sets" in message
    assert "contextual_completed_human_scoring_sheets" in message


def test_benchmark_schema_discipline_is_independent_of_artifact_index(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    _initialize_both(database)
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO schema_version(version) VALUES (?)",
            (SCHEMA_VERSION + 1,),
        )

    index_status, _ = _schema_check(database)
    benchmark_status, benchmark_message = _benchmark_schema_check(database)

    assert index_status is DiagnosticStatus.FAILED
    assert benchmark_status is DiagnosticStatus.PASSED
    assert f"version {BENCHMARK_TRACE_SCHEMA_VERSION}" in benchmark_message
