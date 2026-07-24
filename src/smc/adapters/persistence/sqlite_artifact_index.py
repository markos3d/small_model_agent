import sqlite3
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from smc.domain.artifact import RepositoryArtifact
from smc.domain.fingerprint import FingerprintAlgorithm, SourceFingerprint
from smc.domain.relationship import ArtifactRelationship
from smc.domain.scan import ScanRecord, ScanStatus


class SQLiteArtifactIndex:
    def __init__(self, path: Path) -> None:
        self._path = path

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        initial_migration = (
            files("smc.adapters.persistence.migrations")
            .joinpath("001_initial.sql")
            .read_text(encoding="utf-8")
        )
        with sqlite3.connect(self._path) as connection:
            connection.executescript(initial_migration)
            current_version = connection.execute(
                "SELECT MAX(version) FROM schema_version"
            ).fetchone()[0]
            if current_version < 2:
                fingerprint_migration = (
                    files("smc.adapters.persistence.migrations")
                    .joinpath("002_fingerprint_schema_version.sql")
                    .read_text(encoding="utf-8")
                )
                connection.executescript(fingerprint_migration)

    def load_active_fingerprints(self, repository_id: str) -> tuple[SourceFingerprint, ...]:
        with sqlite3.connect(self._path) as connection:
            rows = connection.execute(
                """
                SELECT fingerprint_schema_version, path, algorithm, algorithm_version,
                       digest, size_bytes
                FROM fingerprints
                WHERE repository_id = ? AND active = 1
                ORDER BY path
                """,
                (repository_id,),
            ).fetchall()
        return tuple(
            SourceFingerprint(
                schema_version=fingerprint_schema_version,
                path=path,
                algorithm=FingerprintAlgorithm(algorithm),
                algorithm_version=algorithm_version,
                digest=digest,
                size_bytes=size_bytes,
            )
            for (
                fingerprint_schema_version,
                path,
                algorithm,
                algorithm_version,
                digest,
                size_bytes,
            ) in rows
        )

    def store_completed_scan(
        self,
        scan: ScanRecord,
        artifacts: Sequence[RepositoryArtifact],
        relationships: Sequence[ArtifactRelationship],
        fingerprints: Sequence[SourceFingerprint] = (),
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
            connection.execute(
                "UPDATE fingerprints SET active = 0 WHERE repository_id = ?",
                (scan.repository_id,),
            )
            for fingerprint in sorted(fingerprints, key=lambda item: item.path):
                connection.execute(
                    """
                    INSERT INTO fingerprints(
                        repository_id, path, fingerprint_schema_version, algorithm,
                        algorithm_version, digest, size_bytes, modified_ns, active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1)
                    ON CONFLICT(repository_id, path) DO UPDATE SET
                        fingerprint_schema_version = excluded.fingerprint_schema_version,
                        algorithm = excluded.algorithm,
                        algorithm_version = excluded.algorithm_version,
                        digest = excluded.digest,
                        size_bytes = excluded.size_bytes,
                        modified_ns = excluded.modified_ns,
                        active = 1
                    """,
                    (
                        scan.repository_id,
                        fingerprint.path,
                        fingerprint.schema_version,
                        fingerprint.algorithm.value,
                        fingerprint.algorithm_version,
                        fingerprint.digest,
                        fingerprint.size_bytes,
                    ),
                )
