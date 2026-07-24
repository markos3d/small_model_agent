import sqlite3
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from smc.domain.artifact import RepositoryArtifact
from smc.domain.relationship import ArtifactRelationship
from smc.domain.scan import ScanRecord, ScanStatus


class SQLiteArtifactIndex:
    def __init__(self, path: Path) -> None:
        self._path = path

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        migration = (
            files("smc.adapters.persistence.migrations")
            .joinpath("001_initial.sql")
            .read_text(encoding="utf-8")
        )
        with sqlite3.connect(self._path) as connection:
            connection.executescript(migration)

    def store_completed_scan(
        self,
        scan: ScanRecord,
        artifacts: Sequence[RepositoryArtifact],
        relationships: Sequence[ArtifactRelationship],
    ) -> None:
        if scan.status is not ScanStatus.COMPLETED or scan.completed_at is None:
            raise ValueError("only completed scans can be stored")

        with sqlite3.connect(self._path) as connection:
            connection.execute(
                """
                INSERT INTO scans(
                    id, repository_id, started_at, completed_at, status, schema_version
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    scan.id,
                    scan.repository_id,
                    scan.started_at.isoformat(),
                    scan.completed_at.isoformat(),
                    scan.status.value,
                    scan.schema_version,
                ),
            )
            for artifact in artifacts:
                classification = artifact.classification
                connection.execute(
                    """
                    INSERT INTO artifacts(
                        scan_id, artifact_id, path, language, artifact_type, role,
                        quality, confidence, classification_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        scan.id,
                        artifact.id,
                        artifact.path,
                        artifact.language,
                        artifact.artifact_type,
                        classification.role.value,
                        classification.quality.value,
                        classification.confidence,
                        classification.model_dump_json(),
                    ),
                )
            for relationship in relationships:
                connection.execute(
                    """
                    INSERT INTO relationships(
                        scan_id, source_id, target_id, kind, confidence, reason
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        scan.id,
                        relationship.source_id,
                        relationship.target_id,
                        relationship.kind.value,
                        relationship.confidence,
                        relationship.reason,
                    ),
                )
