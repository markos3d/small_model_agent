import sqlite3
from datetime import UTC, datetime, timedelta
from importlib.resources import files
from pathlib import Path

import pytest

from smc.adapters.persistence.sqlite_artifact_index import (
    SCHEMA_VERSION,
    SQLiteArtifactIndex,
)
from smc.application.ports.source_parser import ParseResult
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    OverrideProvenance,
    RepositoryArtifact,
)
from smc.domain.fingerprint import SourceFingerprint, fingerprint_source_text
from smc.domain.parser import ParsedArtifact, ParsedArtifactKind, stable_artifact_id
from smc.domain.policies import production_pattern_eligibility
from smc.domain.relationship import ArtifactRelationship, RelationshipKind
from smc.domain.scan import ScanRecord, ScanStatus

BASE_TIME = datetime(2026, 7, 25, 10, 0, tzinfo=UTC)


def test_latest_scan_lookup_does_not_create_missing_database(tmp_path: Path) -> None:
    path = tmp_path / "missing.sqlite"
    with pytest.raises(sqlite3.OperationalError):
        SQLiteArtifactIndex(path).load_latest_completed_scan("repo-1")
    assert not path.exists()


def test_latest_scan_lookup_uses_read_only_connection_and_closes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "index # č.sqlite"
    index = SQLiteArtifactIndex(path)
    index.initialize()
    original_connect = sqlite3.connect
    connections = []

    def observe_connect(*args, **kwargs):
        connection = original_connect(*args, **kwargs)
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("CREATE TABLE unwanted(value TEXT)")
        connections.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", observe_connect)
    assert index.load_latest_completed_scan("repo-1") is None
    assert len(connections) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connections[0].execute("SELECT 1")


def _scan(
    scan_id: str,
    repository_id: str = "repo-1",
    *,
    offset: int = 0,
    schema_version: int = 1,
) -> ScanRecord:
    started = BASE_TIME + timedelta(minutes=offset)
    return ScanRecord(
        id=scan_id,
        repository_id=repository_id,
        started_at=started,
        completed_at=started + timedelta(seconds=3),
        status=ScanStatus.COMPLETED,
        schema_version=schema_version,
    )


def _artifact(
    artifact_id: str,
    path: str,
    *,
    artifact_type: str = "typescript_source",
    role: ArtifactRole = ArtifactRole.PRODUCTION,
    quality: ArtifactQuality = ArtifactQuality.APPROVED_CANDIDATE,
    symbols: tuple[str, ...] = (),
    override: bool = False,
) -> RepositoryArtifact:
    reasons = [
        EvidenceSignal(
            code="production_source_structure",
            path=path,
            detail="recognized production source",
        )
    ]
    provenance = None
    if override:
        reasons.append(
            EvidenceSignal(
                code="manual_override_quality",
                path=path,
                detail="reviewed and approved",
            )
        )
        provenance = OverrideProvenance(
            source=".smc/classifications.yaml",
            reason="architecture review",
            author="team@example.test",
        )
    return RepositoryArtifact(
        id=artifact_id,
        path=path,
        language="typescript",
        artifact_type=artifact_type,
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1.0 if override else 0.91,
            reasons=tuple(reasons),
            override_provenance=provenance,
        ),
        symbols=symbols,
    )


def _relationship(
    source_id: str, target_id: str, *, reason: str = "static dependency"
) -> ArtifactRelationship:
    return ArtifactRelationship(
        source_id=source_id,
        target_id=target_id,
        kind=RelationshipKind.IMPORTS,
        confidence=0.97,
        reason=reason,
    )


def _fingerprint(path: str, content: str) -> SourceFingerprint:
    return fingerprint_source_text(path, content, size_bytes=len(content.encode()))


def test_initialize_is_idempotent_and_fresh_database_reaches_current_schema(
    tmp_path: Path,
) -> None:
    database = tmp_path / ".smc/smc.db"
    index = SQLiteArtifactIndex(database)

    index.initialize()
    index.initialize()

    with sqlite3.connect(database) as connection:
        versions = connection.execute(
            "SELECT version FROM schema_version ORDER BY version"
        ).fetchall()
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
    assert versions == [(version,) for version in range(1, SCHEMA_VERSION + 1)]
    assert {
        "scans",
        "artifacts",
        "relationships",
        "fingerprints",
        "scan_fingerprints",
        "parse_results",
    } <= tables


def test_completed_parse_results_round_trip_for_incremental_reuse(tmp_path: Path) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    path = "src/example.ts"
    parsed_artifact = ParsedArtifact(
        id=stable_artifact_id(path, ParsedArtifactKind.TYPESCRIPT_SOURCE),
        path=path,
        kind=ParsedArtifactKind.TYPESCRIPT_SOURCE,
        language="typescript",
        symbols=("Example",),
    )
    parse_result = ParseResult(
        path=path,
        symbols=("Example",),
        imports=(),
        artifacts=(parsed_artifact,),
        relationships=(),
    )

    index.store_completed_scan(
        _scan("scan"),
        (_artifact(parsed_artifact.id, path, symbols=("Example",)),),
        (),
        (_fingerprint(path, "export class Example {}"),),
        (parse_result,),
    )

    assert index.load_latest_completed_parse_results("repo-1") == (parse_result,)
    assert index.load_latest_completed_parse_results("missing") == ()


def test_schema_version_two_database_upgrades_and_backfills_latest_fingerprints(
    tmp_path: Path,
) -> None:
    database = tmp_path / "version-2.db"
    migration_root = files("smc.adapters.persistence.migrations")
    with sqlite3.connect(database) as connection:
        connection.executescript(
            migration_root.joinpath("001_initial.sql").read_text(encoding="utf-8")
        )
        connection.executescript(
            migration_root.joinpath("002_fingerprint_schema_version.sql").read_text(
                encoding="utf-8"
            )
        )
        connection.execute(
            """
            INSERT INTO scans(id, repository_id, started_at, completed_at, status, schema_version)
            VALUES ('old-scan', 'repo-1', ?, ?, 'completed', 1)
            """,
            (BASE_TIME.isoformat(), (BASE_TIME + timedelta(seconds=1)).isoformat()),
        )
        fingerprint = _fingerprint("src/old.ts", "old")
        connection.execute(
            """
            INSERT INTO fingerprints(
                repository_id, path, algorithm, algorithm_version, digest, size_bytes,
                modified_ns, active, fingerprint_schema_version
            ) VALUES ('repo-1', ?, ?, ?, ?, ?, 0, 1, ?)
            """,
            (
                fingerprint.path,
                fingerprint.algorithm.value,
                fingerprint.algorithm_version,
                fingerprint.digest,
                fingerprint.size_bytes,
                fingerprint.schema_version,
            ),
        )

    index = SQLiteArtifactIndex(database)
    index.initialize()

    snapshot = index.load_latest_completed_scan("repo-1")
    assert snapshot is not None
    assert snapshot.scan.id == "old-scan"
    assert snapshot.fingerprints == (fingerprint,)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT MAX(version) FROM schema_version").fetchone() == (
            SCHEMA_VERSION,
        )
        columns = {row[1] for row in connection.execute("PRAGMA table_info(artifacts)").fetchall()}
    assert "symbols_json" in columns


def test_completed_scan_round_trips_complete_domain_snapshot_deterministically(
    tmp_path: Path,
) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    controller = _artifact(
        "controller",
        "src/controller.ts",
        artifact_type="angular_component",
        symbols=("Controller", "helper"),
        override=True,
        quality=ArtifactQuality.APPROVED,
    )
    service = _artifact(
        "service",
        "src/service.ts",
        artifact_type="angular_service",
        symbols=("Service",),
    )
    fingerprints = (
        _fingerprint(service.path, "service"),
        _fingerprint(controller.path, "controller").model_copy(
            update={"schema_version": 4, "algorithm_version": 9}
        ),
    )
    relationship = _relationship("controller", "service")
    scan = _scan("scan-1", schema_version=7)

    index.store_completed_scan(
        scan,
        (service, controller),
        (relationship,),
        fingerprints,
    )

    first = index.load_latest_completed_scan("repo-1")
    second = index.load_completed_scan("repo-1", "scan-1")
    third = index.load_latest_completed_scan("repo-1")
    assert first == second == third
    assert first is not None
    assert first.scan == scan
    assert first.artifacts == (controller, service)
    assert first.artifacts[0].symbols == ("Controller", "helper")
    assert first.artifacts[0].classification.reasons == controller.classification.reasons
    assert (
        first.artifacts[0].classification.override_provenance
        == controller.classification.override_provenance
    )
    assert first.relationships == (relationship,)
    assert first.fingerprints == tuple(sorted(fingerprints, key=lambda item: item.path))
    assert first.fingerprints[0].schema_version == fingerprints[1].schema_version
    assert first.fingerprints[0].algorithm_version == fingerprints[1].algorithm_version


def test_latest_and_historical_snapshots_are_repository_isolated(tmp_path: Path) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    repo_one_first = _scan("repo-1-first", offset=1)
    repo_two = _scan("repo-2-only", "repo-2", offset=2)
    repo_one_latest = _scan("repo-1-latest", offset=3)
    index.store_completed_scan(
        repo_one_first,
        (_artifact("old", "src/old.ts"),),
        (),
        (_fingerprint("src/old.ts", "old"),),
    )
    index.store_completed_scan(
        repo_two,
        (_artifact("other", "src/other.ts"),),
        (),
        (_fingerprint("src/other.ts", "other"),),
    )
    index.store_completed_scan(
        repo_one_latest,
        (_artifact("new", "src/new.ts"),),
        (),
        (_fingerprint("src/new.ts", "new"),),
    )

    latest_one = index.load_latest_completed_scan("repo-1")
    latest_two = index.load_latest_completed_scan("repo-2")
    assert latest_one is not None and latest_one.scan.id == "repo-1-latest"
    assert latest_two is not None and latest_two.scan.id == "repo-2-only"
    assert index.load_completed_scan("repo-2", "repo-1-first") is None
    assert index.load_completed_scan("repo-1", "repo-1-first") is not None
    assert [scan.id for scan in index.load_completed_scan_history("repo-1")] == [
        "repo-1-first",
        "repo-1-latest",
    ]
    assert index.load_active_fingerprints("repo-1") == (_fingerprint("src/new.ts", "new"),)
    assert index.load_active_fingerprints("repo-2") == (_fingerprint("src/other.ts", "other"),)


def test_later_and_empty_scans_remove_current_artifacts_and_stale_relationships_only(
    tmp_path: Path,
) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    left = _artifact("stable-left", "src/left.ts", symbols=("Left",))
    right = _artifact("right", "src/right.ts")
    first = _scan("first")
    index.store_completed_scan(
        first,
        (left, right),
        (_relationship("stable-left", "right"),),
        (_fingerprint("src/left.ts", "v1"), _fingerprint("src/right.ts", "right")),
    )
    changed_left = left.model_copy(update={"symbols": ("Left", "NewSymbol")})
    second = _scan("second", offset=1)
    index.store_completed_scan(
        second,
        (changed_left,),
        (),
        (_fingerprint("src/left.ts", "v2"),),
    )

    current = index.load_latest_completed_scan("repo-1")
    historical = index.load_completed_scan("repo-1", "first")
    assert current is not None
    assert current.artifacts == (changed_left,)
    assert current.artifacts[0].id == left.id
    assert current.relationships == ()
    assert historical is not None
    assert historical.artifacts == (left, right)
    assert historical.relationships == (_relationship("stable-left", "right"),)

    empty = _scan("empty", offset=2)
    index.store_completed_scan(empty, (), (), ())
    latest = index.load_latest_completed_scan("repo-1")
    assert latest is not None
    assert latest.scan == empty
    assert latest.artifacts == latest.relationships == latest.fingerprints == ()
    assert index.load_active_fingerprints("repo-1") == ()
    assert index.load_completed_scan("repo-1", "first") == historical


def test_discard_completed_scan_restores_previous_snapshot_and_active_fingerprints(
    tmp_path: Path,
) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    first_fingerprint = _fingerprint("src/first.ts", "first")
    index.store_completed_scan(_scan("first"), (), (), (first_fingerprint,))
    index.store_completed_scan(
        _scan("unpublished", offset=1),
        (),
        (),
        (_fingerprint("src/second.ts", "second"),),
    )

    index.discard_completed_scan("repo-1", "unpublished")

    latest = index.load_latest_completed_scan("repo-1")
    assert latest is not None and latest.scan.id == "first"
    assert index.load_active_fingerprints("repo-1") == (first_fingerprint,)
    assert index.load_completed_scan("repo-1", "unpublished") is None


def test_invalid_relationship_rejects_transaction_and_preserves_previous_state(
    tmp_path: Path,
) -> None:
    database = tmp_path / "index.db"
    index = SQLiteArtifactIndex(database)
    index.initialize()
    first = _scan("first")
    artifact = _artifact("artifact", "src/artifact.ts")
    fingerprint = _fingerprint("src/artifact.ts", "first")
    index.store_completed_scan(first, (artifact,), (), (fingerprint,))

    with pytest.raises(ValueError, match="endpoints must belong"):
        index.store_completed_scan(
            _scan("invalid", offset=1),
            (artifact,),
            (_relationship("artifact", "missing"),),
            (_fingerprint("src/artifact.ts", "changed"),),
        )

    assert index.load_latest_completed_scan("repo-1") is not None
    assert index.load_latest_completed_scan("repo-1").scan == first  # type: ignore[union-attr]
    assert index.load_active_fingerprints("repo-1") == (fingerprint,)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM scans WHERE id = 'invalid'").fetchone() == (
            0,
        )


@pytest.mark.parametrize("conflict", ["duplicate_id", "logical_identity"])
def test_duplicate_or_conflicting_artifacts_reject_complete_transaction(
    tmp_path: Path, conflict: str
) -> None:
    index = SQLiteArtifactIndex(tmp_path / f"{conflict}.db")
    index.initialize()
    first = _artifact("first", "src/first.ts")
    if conflict == "duplicate_id":
        second = _artifact("first", "src/second.ts")
    else:
        second = first.model_copy(update={"id": "different"})

    with pytest.raises(ValueError, match="artifact"):
        index.store_completed_scan(_scan("invalid"), (first, second), ())

    assert index.load_latest_completed_scan("repo-1") is None


def test_duplicate_and_conflicting_relationships_are_rejected(tmp_path: Path) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    artifacts = (
        _artifact("left", "src/left.ts"),
        _artifact("right", "src/right.ts"),
    )
    relationship = _relationship("left", "right")
    conflicting = relationship.model_copy(update={"reason": "different evidence"})

    with pytest.raises(ValueError, match="duplicate or conflicting relationship"):
        index.store_completed_scan(
            _scan("invalid"),
            artifacts,
            (relationship, conflicting),
        )


def test_incomplete_or_failed_scans_cannot_replace_latest_completed_scan(
    tmp_path: Path,
) -> None:
    index = SQLiteArtifactIndex(tmp_path / "index.db")
    index.initialize()
    completed = _scan("completed")
    index.store_completed_scan(completed, (), ())
    failed = ScanRecord(
        id="failed",
        repository_id="repo-1",
        started_at=BASE_TIME + timedelta(minutes=1),
        status=ScanStatus.FAILED,
        schema_version=1,
    )

    with pytest.raises(ValueError, match="completed scan"):
        index.store_completed_scan(failed, (), ())

    latest = index.load_latest_completed_scan("repo-1")
    assert latest is not None and latest.scan == completed


def test_database_failure_rolls_back_scan_and_active_fingerprint_changes(
    tmp_path: Path,
) -> None:
    database = tmp_path / "index.db"
    index = SQLiteArtifactIndex(database)
    index.initialize()
    original = _fingerprint("src/original.ts", "original")
    index.store_completed_scan(_scan("first"), (), (), (original,))
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TRIGGER fail_relationship_insert
            BEFORE INSERT ON relationships
            BEGIN
                SELECT RAISE(ABORT, 'forced relationship failure');
            END
            """
        )

    artifacts = (
        _artifact("left", "src/left.ts"),
        _artifact("right", "src/right.ts"),
    )
    with pytest.raises(sqlite3.IntegrityError, match="forced relationship failure"):
        index.store_completed_scan(
            _scan("second", offset=1),
            artifacts,
            (_relationship("left", "right"),),
            (_fingerprint("src/left.ts", "changed"),),
        )

    latest = index.load_latest_completed_scan("repo-1")
    assert latest is not None and latest.scan.id == "first"
    assert index.load_active_fingerprints("repo-1") == (original,)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM scans WHERE id = 'second'").fetchone() == (
            0,
        )


@pytest.mark.parametrize(
    ("table", "column", "value", "error"),
    [
        ("artifacts", "classification_json", '{"role":"invalid"}', "artifact model"),
        ("artifacts", "role", "invalid_role", "artifact model"),
        ("relationships", "kind", "invalid_kind", "relationship"),
        ("scan_fingerprints", "algorithm", "invalid_algorithm", "fingerprint"),
    ],
)
def test_malformed_or_invalid_persisted_values_fail_actionably(
    tmp_path: Path,
    table: str,
    column: str,
    value: str,
    error: str,
) -> None:
    database = tmp_path / f"{table}.db"
    index = SQLiteArtifactIndex(database)
    index.initialize()
    artifacts = (
        _artifact("left", "src/left.ts"),
        _artifact("right", "src/right.ts"),
    )
    index.store_completed_scan(
        _scan("scan"),
        artifacts,
        (_relationship("left", "right"),),
        (_fingerprint("src/left.ts", "left"),),
    )
    with sqlite3.connect(database) as connection:
        connection.execute(f"UPDATE {table} SET {column} = ?", (value,))

    with pytest.raises(ValueError, match=error):
        index.load_latest_completed_scan("repo-1")


@pytest.mark.parametrize(
    ("role", "quality", "reason_code", "expected_eligible"),
    [
        (ArtifactRole.TEST, ArtifactQuality.NEUTRAL, "test_path", False),
        (ArtifactRole.MOCK, ArtifactQuality.FORBIDDEN, "mock_path", False),
        (ArtifactRole.DEMO, ArtifactQuality.FORBIDDEN, "demo_path", False),
        (ArtifactRole.STORYBOOK, ArtifactQuality.FORBIDDEN, "storybook_path", False),
        (ArtifactRole.GENERATED, ArtifactQuality.FORBIDDEN, "generated_path", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.DISCOURAGED, "deprecated_path", False),
        (ArtifactRole.UNKNOWN, ArtifactQuality.UNKNOWN, "unknown_role", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.APPROVED, "manual_review", True),
        (
            ArtifactRole.PRODUCTION,
            ArtifactQuality.APPROVED_CANDIDATE,
            "production_source",
            True,
        ),
    ],
)
def test_production_pattern_eligibility_is_preserved_after_round_trip(
    tmp_path: Path,
    role: ArtifactRole,
    quality: ArtifactQuality,
    reason_code: str,
    expected_eligible: bool,
) -> None:
    index = SQLiteArtifactIndex(tmp_path / f"{role.value}-{quality.value}.db")
    index.initialize()
    path = f"src/{role.value}.ts"
    artifact = RepositoryArtifact(
        id=f"{role.value}-{quality.value}",
        path=path,
        artifact_type="typescript_source",
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=0.99,
            reasons=(EvidenceSignal(code=reason_code, path=path, detail="safety evidence"),),
        ),
    )
    index.store_completed_scan(_scan("scan"), (artifact,), ())

    snapshot = index.load_latest_completed_scan("repo-1")
    assert snapshot is not None
    assert snapshot.artifacts == (artifact,)
    assert production_pattern_eligibility(snapshot.artifacts[0]).eligible is expected_eligible
