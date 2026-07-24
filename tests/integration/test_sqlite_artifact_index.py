import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.scan import ScanRecord, ScanStatus


def test_initialize_is_idempotent_and_sets_schema_version(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    index = SQLiteArtifactIndex(database)

    index.initialize()
    index.initialize()

    with sqlite3.connect(database) as connection:
        version = connection.execute("SELECT MAX(version) FROM schema_version").fetchone()
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
    assert version == (1,)
    assert {"scans", "artifacts", "relationships", "fingerprints"} <= tables


def test_completed_scan_is_stored_atomically(tmp_path: Path) -> None:
    database = tmp_path / ".smc/smc.db"
    index = SQLiteArtifactIndex(database)
    index.initialize()
    timestamp = datetime.now(UTC)
    scan = ScanRecord(
        id="scan-1",
        repository_id="repo-1",
        started_at=timestamp,
        completed_at=timestamp,
        status=ScanStatus.COMPLETED,
        schema_version=1,
    )
    classification = ArtifactClassification(
        role=ArtifactRole.PRODUCTION,
        quality=ArtifactQuality.APPROVED_CANDIDATE,
        confidence=0.9,
        reasons=(EvidenceSignal(code="source_path", detail="production source path"),),
    )
    duplicate_artifacts = [
        RepositoryArtifact(
            id="duplicate",
            path=f"src/file-{position}.ts",
            artifact_type="typescript_source",
            classification=classification,
        )
        for position in range(2)
    ]

    with pytest.raises(sqlite3.IntegrityError):
        index.store_completed_scan(scan, duplicate_artifacts, [])

    with sqlite3.connect(database) as connection:
        scan_count = connection.execute("SELECT COUNT(*) FROM scans").fetchone()
        artifact_count = connection.execute("SELECT COUNT(*) FROM artifacts").fetchone()
    assert scan_count == (0,)
    assert artifact_count == (0,)
