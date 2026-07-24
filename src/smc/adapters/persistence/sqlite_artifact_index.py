from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from importlib.resources import files
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from smc.domain.artifact import ArtifactClassification, RepositoryArtifact
from smc.domain.fingerprint import SourceFingerprint
from smc.domain.relationship import ArtifactRelationship
from smc.domain.scan import RepositoryScanSnapshot, ScanRecord, ScanStatus

SCHEMA_VERSION = 3
ModelT = TypeVar("ModelT", bound=BaseModel)


class SQLiteArtifactIndex:
    def __init__(self, path: Path) -> None:
        self._path = path

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        migration_root = files("smc.adapters.persistence.migrations")
        migrations = tuple(
            sorted(
                (
                    (int(resource.name.split("_", maxsplit=1)[0]), resource)
                    for resource in migration_root.iterdir()
                    if resource.name.endswith(".sql")
                ),
                key=lambda item: item[0],
            )
        )
        expected_versions = tuple(range(1, SCHEMA_VERSION + 1))
        if tuple(version for version, _ in migrations) != expected_versions:
            raise RuntimeError(f"packaged SQLite migrations must be versions {expected_versions}")

        with sqlite3.connect(self._path) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            applied = _applied_schema_versions(connection)
            if applied and applied != set(range(1, max(applied) + 1)):
                raise RuntimeError(
                    f"database has non-contiguous schema versions: {sorted(applied)}"
                )
            if applied and max(applied) > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema version {max(applied)} is newer than supported "
                    f"version {SCHEMA_VERSION}"
                )
            for version, resource in migrations:
                if version in applied:
                    continue
                script = resource.read_text(encoding="utf-8")
                try:
                    connection.execute("BEGIN IMMEDIATE")
                    for statement in _sql_statements(script):
                        connection.execute(statement)
                    stored = connection.execute(
                        "SELECT 1 FROM schema_version WHERE version = ?", (version,)
                    ).fetchone()
                    if stored is None:
                        raise RuntimeError(
                            f"migration {resource.name} did not record schema version {version}"
                        )
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise

    def load_active_fingerprints(self, repository_id: str) -> tuple[SourceFingerprint, ...]:
        with self._connect() as connection:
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
            self._fingerprint_from_row(row, context=f"active fingerprint for {repository_id}")
            for row in rows
        )

    def load_latest_completed_scan(self, repository_id: str) -> RepositoryScanSnapshot | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id
                FROM scans
                WHERE repository_id = ? AND status = ?
                ORDER BY completed_at DESC, id DESC
                LIMIT 1
                """,
                (repository_id, ScanStatus.COMPLETED.value),
            ).fetchone()
            if row is None:
                return None
            return self._load_snapshot(connection, repository_id, str(row[0]))

    def load_completed_scan(
        self, repository_id: str, scan_id: str
    ) -> RepositoryScanSnapshot | None:
        with self._connect() as connection:
            return self._load_snapshot(connection, repository_id, scan_id)

    def load_completed_scan_history(self, repository_id: str) -> tuple[ScanRecord, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, repository_id, started_at, completed_at, status, schema_version
                FROM scans
                WHERE repository_id = ? AND status = ?
                ORDER BY completed_at, id
                """,
                (repository_id, ScanStatus.COMPLETED.value),
            ).fetchall()
        return tuple(
            self._validated_model(
                ScanRecord,
                {
                    "id": row[0],
                    "repository_id": row[1],
                    "started_at": row[2],
                    "completed_at": row[3],
                    "status": row[4],
                    "schema_version": row[5],
                },
                context=f"scan metadata {row[0]}",
            )
            for row in rows
        )

    def store_completed_scan(
        self,
        scan: ScanRecord,
        artifacts: Sequence[RepositoryArtifact],
        relationships: Sequence[ArtifactRelationship],
        fingerprints: Sequence[SourceFingerprint] = (),
    ) -> None:
        snapshot = RepositoryScanSnapshot(
            scan=scan,
            artifacts=tuple(artifacts),
            relationships=tuple(relationships),
            fingerprints=tuple(fingerprints),
        )
        ordered_artifacts = tuple(
            sorted(snapshot.artifacts, key=lambda item: (item.path, item.artifact_type, item.id))
        )
        ordered_relationships = tuple(
            sorted(
                snapshot.relationships,
                key=lambda item: (
                    item.source_id,
                    item.kind.value,
                    item.target_id,
                    item.reason,
                ),
            )
        )
        ordered_fingerprints = tuple(sorted(snapshot.fingerprints, key=lambda item: item.path))

        with self._connect() as connection:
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
                    scan.completed_at.isoformat() if scan.completed_at is not None else None,
                    scan.status.value,
                    scan.schema_version,
                ),
            )
            connection.executemany(
                """
                INSERT INTO artifacts(
                    scan_id, artifact_id, path, language, artifact_type, role,
                    quality, confidence, classification_json, symbols_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (
                        scan.id,
                        artifact.id,
                        artifact.path,
                        artifact.language,
                        artifact.artifact_type,
                        artifact.classification.role.value,
                        artifact.classification.quality.value,
                        artifact.classification.confidence,
                        artifact.classification.model_dump_json(),
                        json.dumps(artifact.symbols, separators=(",", ":")),
                    )
                    for artifact in ordered_artifacts
                ),
            )
            connection.executemany(
                """
                INSERT INTO relationships(
                    scan_id, source_id, target_id, kind, confidence, reason
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    (
                        scan.id,
                        relationship.source_id,
                        relationship.target_id,
                        relationship.kind.value,
                        relationship.confidence,
                        relationship.reason,
                    )
                    for relationship in ordered_relationships
                ),
            )
            connection.executemany(
                """
                INSERT INTO scan_fingerprints(
                    scan_id, path, fingerprint_schema_version, algorithm,
                    algorithm_version, digest, size_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (
                        scan.id,
                        fingerprint.path,
                        fingerprint.schema_version,
                        fingerprint.algorithm.value,
                        fingerprint.algorithm_version,
                        fingerprint.digest,
                        fingerprint.size_bytes,
                    )
                    for fingerprint in ordered_fingerprints
                ),
            )
            connection.execute(
                "UPDATE fingerprints SET active = 0 WHERE repository_id = ?",
                (scan.repository_id,),
            )
            connection.executemany(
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
                    (
                        scan.repository_id,
                        fingerprint.path,
                        fingerprint.schema_version,
                        fingerprint.algorithm.value,
                        fingerprint.algorithm_version,
                        fingerprint.digest,
                        fingerprint.size_bytes,
                    )
                    for fingerprint in ordered_fingerprints
                ),
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _load_snapshot(
        self, connection: sqlite3.Connection, repository_id: str, scan_id: str
    ) -> RepositoryScanSnapshot | None:
        scan_row = connection.execute(
            """
            SELECT id, repository_id, started_at, completed_at, status, schema_version
            FROM scans
            WHERE repository_id = ? AND id = ? AND status = ?
            """,
            (repository_id, scan_id, ScanStatus.COMPLETED.value),
        ).fetchone()
        if scan_row is None:
            return None

        scan = self._validated_model(
            ScanRecord,
            {
                "id": scan_row[0],
                "repository_id": scan_row[1],
                "started_at": scan_row[2],
                "completed_at": scan_row[3],
                "status": scan_row[4],
                "schema_version": scan_row[5],
            },
            context=f"scan metadata {scan_id}",
        )
        artifact_rows = connection.execute(
            """
            SELECT artifact_id, path, language, artifact_type, role, quality, confidence,
                   classification_json, symbols_json
            FROM artifacts
            WHERE scan_id = ?
            ORDER BY path, artifact_type, artifact_id
            """,
            (scan_id,),
        ).fetchall()
        artifacts = tuple(self._artifact_from_row(row, scan_id=scan_id) for row in artifact_rows)
        relationship_rows = connection.execute(
            """
            SELECT source_id, target_id, kind, confidence, reason
            FROM relationships
            WHERE scan_id = ?
            ORDER BY source_id, kind, target_id, reason
            """,
            (scan_id,),
        ).fetchall()
        relationships = tuple(
            self._validated_model(
                ArtifactRelationship,
                {
                    "source_id": row[0],
                    "target_id": row[1],
                    "kind": row[2],
                    "confidence": row[3],
                    "reason": row[4],
                },
                context=f"relationship in scan {scan_id}",
            )
            for row in relationship_rows
        )
        fingerprint_rows = connection.execute(
            """
            SELECT fingerprint_schema_version, path, algorithm, algorithm_version,
                   digest, size_bytes
            FROM scan_fingerprints
            WHERE scan_id = ?
            ORDER BY path
            """,
            (scan_id,),
        ).fetchall()
        fingerprints = tuple(
            self._fingerprint_from_row(row, context=f"fingerprint in scan {scan_id}")
            for row in fingerprint_rows
        )
        return self._validated_model(
            RepositoryScanSnapshot,
            {
                "scan": scan,
                "artifacts": artifacts,
                "relationships": relationships,
                "fingerprints": fingerprints,
            },
            context=f"repository snapshot {scan_id}",
        )

    def _artifact_from_row(
        self, row: sqlite3.Row | tuple[Any, ...], *, scan_id: str
    ) -> RepositoryArtifact:
        try:
            classification = ArtifactClassification.model_validate_json(row[7])
            symbols_value = json.loads(row[8])
        except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as error:
            raise ValueError(
                f"invalid persisted artifact model {row[0]} in scan {scan_id}: {error}"
            ) from error
        if (
            classification.role.value != row[4]
            or classification.quality.value != row[5]
            or classification.confidence != row[6]
        ):
            raise ValueError(
                f"invalid persisted artifact model {row[0]} in scan {scan_id}: "
                "classification columns disagree with classification JSON"
            )
        return self._validated_model(
            RepositoryArtifact,
            {
                "id": row[0],
                "path": row[1],
                "language": row[2],
                "artifact_type": row[3],
                "classification": classification,
                "symbols": symbols_value,
            },
            context=f"artifact {row[0]} in scan {scan_id}",
        )

    def _fingerprint_from_row(
        self, row: sqlite3.Row | tuple[Any, ...], *, context: str
    ) -> SourceFingerprint:
        return self._validated_model(
            SourceFingerprint,
            {
                "schema_version": row[0],
                "path": row[1],
                "algorithm": row[2],
                "algorithm_version": row[3],
                "digest": row[4],
                "size_bytes": row[5],
            },
            context=context,
        )

    @staticmethod
    def _validated_model(model: type[ModelT], value: object, *, context: str) -> ModelT:
        try:
            return model.model_validate(value)
        except (ValidationError, ValueError, TypeError) as error:
            raise ValueError(f"invalid persisted {context}: {error}") from error


def _applied_schema_versions(connection: sqlite3.Connection) -> set[int]:
    exists = connection.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'schema_version'
        """
    ).fetchone()
    if exists is None:
        return set()
    return {int(row[0]) for row in connection.execute("SELECT version FROM schema_version")}


def _sql_statements(script: str) -> Iterable[str]:
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            if statement.strip():
                yield statement
            statement = ""
    if statement.strip():
        raise RuntimeError("packaged SQLite migration contains an incomplete statement")
