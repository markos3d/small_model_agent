import sqlite3
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_artifact_index import (
    SCHEMA_VERSION,
    SQLiteArtifactIndex,
)
from smc.adapters.persistence.sqlite_diagnostics import SQLiteDiagnosticProbe
from smc.application.dto import DiagnosticConfiguration, DiagnosticStatus


def _configuration(database: Path) -> DiagnosticConfiguration:
    return DiagnosticConfiguration(
        project_root=database.parent.parent,
        sqlite_path=database,
        stacks=("angular",),
        max_file_size_bytes=2 * 1024 * 1024,
        allow_internal_symlinks=True,
    )


def _schema_check(database: Path) -> tuple[DiagnosticStatus, str]:
    checks = SQLiteDiagnosticProbe().inspect(_configuration(database))
    check = next(item for item in checks if item.name == "sqlite-schema")
    return check.status, check.message


def test_sqlite_runtime_fresh_initialization_and_current_schema(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    SQLiteArtifactIndex(database).initialize()

    checks = SQLiteDiagnosticProbe().inspect(_configuration(database))

    assert [check.name for check in checks] == [
        "sqlite-runtime",
        "sqlite-initialization",
        "sqlite-schema",
    ]
    assert all(check.status is DiagnosticStatus.PASSED for check in checks)
    assert f"version {SCHEMA_VERSION}" in checks[-1].message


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
