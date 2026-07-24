from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smc.adapters.export import json_manifest_exporter as exporter_module
from smc.adapters.export.json_manifest_exporter import (
    MANIFEST_FILENAMES,
    JsonManifestExporter,
)
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    OverrideProvenance,
    RepositoryArtifact,
)
from smc.domain.export import (
    MANIFEST_SCHEMA_VERSION,
    RepositoryAnalysisExport,
    SkippedSourceReport,
)
from smc.domain.fingerprint import (
    FINGERPRINT_ALGORITHM_VERSION,
    FINGERPRINT_SCHEMA_VERSION,
    FingerprintAlgorithm,
    SourceFingerprint,
)
from smc.domain.parser import ParserWarning
from smc.domain.policies import production_pattern_eligibility
from smc.domain.relationship import ArtifactRelationship, RelationshipKind
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot, ScanRecord, ScanStatus
from smc.domain.stack import (
    StackDetection,
    StackDetectionStatus,
    StackEvidence,
    StackEvidenceKind,
    StackIdentity,
)


def test_exports_complete_versioned_deterministic_manifest_set(tmp_path: Path) -> None:
    analysis = _analysis(tmp_path)
    first = tmp_path / "first" / ".smc"
    second = tmp_path / "second" / ".smc"

    first_paths = JsonManifestExporter().export(analysis, first)
    JsonManifestExporter().export(_reordered_analysis(analysis), second)

    assert tuple(path.name for path in first_paths) == MANIFEST_FILENAMES
    assert all(path.parent == first.resolve() for path in first_paths)
    assert {path.name for path in first.iterdir()} == set(MANIFEST_FILENAMES)
    assert _bytes_by_name(first) == _bytes_by_name(second)
    assert _bytes_by_name(first) == _bytes_by_name(first)

    documents = {
        name: json.loads((first / name).read_bytes())
        for name in MANIFEST_FILENAMES
        if name != "artifacts.jsonl"
    }
    artifact_records = [
        json.loads(line)
        for line in (first / "artifacts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert artifact_records
    assert all(record["schema_version"] == MANIFEST_SCHEMA_VERSION for record in artifact_records)
    assert all(
        document["schema_version"] == MANIFEST_SCHEMA_VERSION for document in documents.values()
    )

    repository = documents["repository.json"]
    assert repository["repository_id"] == "repo-1"
    assert repository["scan_id"] == "scan-1"
    assert repository["repository_commit_sha"] == "abc123"
    assert repository["scan"] == {
        "completed_at": "2026-07-25T10:30:00.000000Z",
        "id": "scan-1",
        "repository_id": "repo-1",
        "schema_version": 3,
        "started_at": "2026-07-25T10:00:00.000000Z",
        "status": "completed",
    }
    assert [stack["stack"] for stack in repository["stacks"]] == ["angular", "spring"]
    assert [item["code"] for item in repository["stacks"][0]["evidence"]] == [
        "angular_manifest",
        "angular_component",
    ]

    artifacts = [record for record in artifact_records if record["record_type"] == "artifact"]
    assert [record["artifact_id"] for record in artifacts] == [
        "artifact-production",
        "artifact-mock",
    ]
    assert artifacts[0]["symbols"] == ["CustomerService", "loadCustomers"]
    assert artifacts[0]["artifact_type"] == "spring_service"
    assert artifacts[0]["classification"]["role"] == "production"
    assert artifacts[0]["classification"]["quality"] == "approved_candidate"
    assert artifacts[0]["classification"]["confidence"] == 0.91
    assert artifacts[0]["classification"]["reasons"] == [
        {
            "code": "manual_override_quality",
            "detail": "reviewed implementation",
            "path": "src/main/CustomerService.java",
        },
        {
            "code": "spring_service_annotation",
            "detail": "Spring service annotation",
            "path": "src/main/CustomerService.java",
        },
    ]
    assert artifacts[0]["classification"]["override_provenance"] == {
        "author": "architecture",
        "reason": "approved during review",
        "source": ".smc/classifications.yaml",
    }
    serialized_mock = artifacts[1]
    reloaded_mock = RepositoryArtifact(
        id=serialized_mock["artifact_id"],
        path=serialized_mock["path"],
        language=serialized_mock["language"],
        artifact_type=serialized_mock["artifact_type"],
        symbols=tuple(serialized_mock["symbols"]),
        classification=ArtifactClassification.model_validate(serialized_mock["classification"]),
    )
    assert not production_pattern_eligibility(reloaded_mock).eligible

    graph = documents["graph.json"]
    assert graph["relationships"] == [
        {
            "confidence": 0.8,
            "kind": "imports",
            "reason": "static import",
            "source_artifact_id": "artifact-production",
            "target_artifact_id": "artifact-mock",
        }
    ]
    exported_ids = {record["artifact_id"] for record in artifacts}
    assert all(
        edge["source_artifact_id"] in exported_ids and edge["target_artifact_id"] in exported_ids
        for edge in graph["relationships"]
    )

    fingerprints = documents["fingerprints.json"]["fingerprints"]
    assert fingerprints == [
        {
            "algorithm": "sha256",
            "algorithm_version": FINGERPRINT_ALGORITHM_VERSION,
            "digest": "a" * 64,
            "fingerprint_schema_version": FINGERPRINT_SCHEMA_VERSION,
            "path": "src/main/CustomerService.java",
            "size_bytes": 123,
        }
    ]
    report = documents["scan-report.json"]
    assert [warning["code"] for warning in report["parser_warnings"]] == [
        "early_warning",
        "late_warning",
    ]
    assert [item["path"] for item in report["skipped_sources"]] == [
        "generated/api.ts",
        "vendor/binary.dat",
    ]
    assert report["classification_overrides"][0]["artifact_id"] == "artifact-production"

    repository_root = str(analysis.repository.root)
    for payload in _bytes_by_name(first).values():
        text = payload.decode("utf-8")
        assert repository_root not in text
    for record in artifacts:
        assert not Path(record["path"]).is_absolute()
        assert "\\" not in record["path"]


def test_empty_snapshot_is_versioned_and_byte_stable(tmp_path: Path) -> None:
    analysis = _analysis(tmp_path, empty=True, commit_sha=None)
    destination = tmp_path / ".smc"

    JsonManifestExporter().export(analysis, destination)
    before = _bytes_by_name(destination)
    JsonManifestExporter().export(analysis, destination)

    assert _bytes_by_name(destination) == before
    artifact_lines = (destination / "artifacts.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(artifact_lines) == 1
    assert json.loads(artifact_lines[0]) == {
        "artifact_count": 0,
        "record_type": "manifest",
        "repository_id": "repo-1",
        "scan_id": "scan-1",
        "schema_version": MANIFEST_SCHEMA_VERSION,
    }
    repository = json.loads((destination / "repository.json").read_bytes())
    assert repository["repository_commit_sha"] is None
    assert repository["summary"]["artifact_count"] == 0
    assert json.loads((destination / "graph.json").read_bytes())["relationships"] == []
    assert json.loads((destination / "fingerprints.json").read_bytes())["fingerprints"] == []


@pytest.mark.parametrize(
    ("role", "quality", "reason_code", "expected_eligible"),
    [
        (ArtifactRole.TEST, ArtifactQuality.NEUTRAL, "test_path", False),
        (ArtifactRole.MOCK, ArtifactQuality.NEUTRAL, "mock_path", False),
        (ArtifactRole.DEMO, ArtifactQuality.NEUTRAL, "demo_path", False),
        (ArtifactRole.STORYBOOK, ArtifactQuality.NEUTRAL, "storybook_path", False),
        (ArtifactRole.GENERATED, ArtifactQuality.NEUTRAL, "generated_header", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.NEUTRAL, "deprecated_annotation", False),
        (ArtifactRole.UNKNOWN, ArtifactQuality.NEUTRAL, "unclassified_source", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.FORBIDDEN, "quality_forbidden", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.DISCOURAGED, "quality_discouraged", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.UNKNOWN, "quality_unknown", False),
        (ArtifactRole.PRODUCTION, ArtifactQuality.APPROVED, "manual_review", True),
        (
            ArtifactRole.PRODUCTION,
            ArtifactQuality.APPROVED_CANDIDATE,
            "production_source",
            True,
        ),
    ],
)
def test_production_pattern_eligibility_survives_manifest_reload(
    tmp_path: Path,
    role: ArtifactRole,
    quality: ArtifactQuality,
    reason_code: str,
    expected_eligible: bool,
) -> None:
    path = "src/item.py"
    artifact = RepositoryArtifact(
        id="stable-artifact-id",
        path=path,
        language="python",
        artifact_type="source_file",
        symbols=("stable_symbol",),
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=0.73,
            reasons=(EvidenceSignal(code=reason_code, path=path, detail="safety evidence"),),
        ),
    )
    empty = _analysis(tmp_path, empty=True)
    analysis = empty.model_copy(
        update={"snapshot": empty.snapshot.model_copy(update={"artifacts": (artifact,)})}
    )
    destination = tmp_path / role.value / quality.value / reason_code / ".smc"

    JsonManifestExporter().export(analysis, destination)

    records = [
        json.loads(line)
        for line in (destination / "artifacts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    record = next(item for item in records if item["record_type"] == "artifact")
    reloaded = RepositoryArtifact(
        id=record["artifact_id"],
        path=record["path"],
        language=record["language"],
        artifact_type=record["artifact_type"],
        symbols=tuple(record["symbols"]),
        classification=ArtifactClassification.model_validate(record["classification"]),
    )
    assert reloaded.id == "stable-artifact-id"
    assert reloaded.symbols == ("stable_symbol",)
    assert reloaded.artifact_type == "source_file"
    assert reloaded.classification.role is role
    assert reloaded.classification.quality is quality
    assert reloaded.classification.confidence == 0.73
    assert production_pattern_eligibility(reloaded).eligible is expected_eligible


def test_invalid_relationship_rejects_export_before_destination_changes(
    tmp_path: Path,
) -> None:
    valid = _analysis(tmp_path)
    destination = tmp_path / ".smc"
    JsonManifestExporter().export(valid, destination)
    before = _bytes_by_name(destination)
    orphan = ArtifactRelationship(
        source_id="artifact-production",
        target_id="missing-artifact",
        kind=RelationshipKind.IMPORTS,
        confidence=0.5,
        reason="invalid fixture",
    )
    invalid_snapshot = RepositoryScanSnapshot.model_construct(
        scan=valid.snapshot.scan,
        artifacts=valid.snapshot.artifacts,
        relationships=(orphan,),
        fingerprints=valid.snapshot.fingerprints,
    )
    invalid = RepositoryAnalysisExport.model_construct(
        repository=valid.repository,
        snapshot=invalid_snapshot,
        stacks=valid.stacks,
        parser_warnings=valid.parser_warnings,
        skipped_sources=valid.skipped_sources,
    )

    with pytest.raises(ValueError, match="relationship endpoints"):
        JsonManifestExporter().export(invalid, destination)

    assert _bytes_by_name(destination) == before


def test_write_failure_restores_complete_previous_set_and_cleans_temporary_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / ".smc"
    exporter = JsonManifestExporter()
    first = _analysis(tmp_path)
    exporter.export(first, destination)
    before = _bytes_by_name(destination)
    unrelated = destination / "notes.txt"
    unrelated.write_text("keep me", encoding="utf-8")
    changed = _analysis(tmp_path, commit_sha="different")
    real_replace = os.replace
    calls = 0

    def fail_first_install(source: str | Path, target: str | Path) -> None:
        nonlocal calls
        calls += 1
        if calls == len(MANIFEST_FILENAMES) + 1:
            raise OSError("simulated replacement failure")
        real_replace(source, target)

    monkeypatch.setattr(exporter_module.os, "replace", fail_first_install)

    with pytest.raises(OSError, match="simulated replacement failure"):
        exporter.export(changed, destination)

    assert _bytes_by_name(destination) == before
    assert unrelated.read_text(encoding="utf-8") == "keep me"
    assert sorted(path.name for path in destination.iterdir()) == sorted(
        (*MANIFEST_FILENAMES, "notes.txt")
    )


def test_temporary_write_failure_does_not_replace_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / ".smc"
    exporter = JsonManifestExporter()
    exporter.export(_analysis(tmp_path), destination)
    before = _bytes_by_name(destination)
    real_write = exporter_module._write_temporary
    calls = 0

    def fail_third_write(directory: Path, label: str, payload: bytes) -> Path:
        nonlocal calls
        calls += 1
        if calls == 3:
            raise OSError("simulated write failure")
        return real_write(directory, label, payload)

    monkeypatch.setattr(exporter_module, "_write_temporary", fail_third_write)

    with pytest.raises(OSError, match="simulated write failure"):
        exporter.export(_analysis(tmp_path, commit_sha="changed"), destination)

    assert _bytes_by_name(destination) == before
    assert {path.name for path in destination.iterdir()} == set(MANIFEST_FILENAMES)


def test_destination_and_output_symlinks_are_rejected(tmp_path: Path) -> None:
    target = tmp_path / "outside"
    target.mkdir()
    destination_link = tmp_path / "destination-link"
    output_destination = tmp_path / ".smc"
    output_destination.mkdir()
    output_target = target / "repository.json"
    output_target.write_text("outside", encoding="utf-8")
    output_link = output_destination / "repository.json"
    try:
        destination_link.symlink_to(target, target_is_directory=True)
        output_link.symlink_to(output_target)
    except OSError as error:
        pytest.skip(f"symlink creation is unavailable: {error}")

    with pytest.raises(ValueError, match="must not contain symlinks"):
        JsonManifestExporter().export(_analysis(tmp_path), destination_link)
    with pytest.raises(ValueError, match="must not replace a symlink"):
        JsonManifestExporter().export(_analysis(tmp_path), output_destination)
    assert output_target.read_text(encoding="utf-8") == "outside"


def test_destination_parent_traversal_is_rejected(tmp_path: Path) -> None:
    destination = tmp_path / "nested" / ".." / "outside"

    with pytest.raises(ValueError, match="parent traversal"):
        JsonManifestExporter().export(_analysis(tmp_path), destination)

    assert not (tmp_path / "outside").exists()


def test_naive_scan_timestamps_are_rejected_before_writes(tmp_path: Path) -> None:
    analysis = _analysis(tmp_path)
    naive_scan = analysis.snapshot.scan.model_copy(
        update={
            "started_at": datetime(2026, 7, 25, 10),
            "completed_at": datetime(2026, 7, 25, 10, 30),
        }
    )
    snapshot = analysis.snapshot.model_copy(update={"scan": naive_scan})
    invalid = analysis.model_copy(update={"snapshot": snapshot})
    destination = tmp_path / ".smc"

    with pytest.raises(ValueError, match="timezone-aware"):
        JsonManifestExporter().export(invalid, destination)

    assert not destination.exists()


def _analysis(
    root: Path,
    *,
    empty: bool = False,
    commit_sha: str | None = "abc123",
) -> RepositoryAnalysisExport:
    scan = ScanRecord(
        id="scan-1",
        repository_id="repo-1",
        started_at=datetime(2026, 7, 25, 12, tzinfo=timezone_plus_two()),
        completed_at=datetime(2026, 7, 25, 12, 30, tzinfo=timezone_plus_two()),
        status=ScanStatus.COMPLETED,
        schema_version=3,
    )
    if empty:
        artifacts: tuple[RepositoryArtifact, ...] = ()
        relationships: tuple[ArtifactRelationship, ...] = ()
        fingerprints: tuple[SourceFingerprint, ...] = ()
        stacks: tuple[StackDetection, ...] = ()
        warnings: tuple[ParserWarning, ...] = ()
        skipped: tuple[SkippedSourceReport, ...] = ()
    else:
        production_path = "src/main/CustomerService.java"
        mock_path = "src/mocks/customer.mock.ts"
        artifacts = (
            RepositoryArtifact(
                id="artifact-mock",
                path=mock_path,
                language="typescript",
                artifact_type="typescript_source",
                symbols=("CUSTOMERS",),
                classification=ArtifactClassification(
                    role=ArtifactRole.MOCK,
                    quality=ArtifactQuality.FORBIDDEN,
                    confidence=1.0,
                    reasons=(
                        EvidenceSignal(
                            code="mock_path",
                            path=mock_path,
                            detail="mock directory",
                        ),
                    ),
                ),
            ),
            RepositoryArtifact(
                id="artifact-production",
                path=production_path,
                language="java",
                artifact_type="spring_service",
                symbols=("CustomerService", "loadCustomers"),
                classification=ArtifactClassification(
                    role=ArtifactRole.PRODUCTION,
                    quality=ArtifactQuality.APPROVED_CANDIDATE,
                    confidence=0.91,
                    reasons=(
                        EvidenceSignal(
                            code="manual_override_quality",
                            path=production_path,
                            detail="reviewed implementation",
                        ),
                        EvidenceSignal(
                            code="spring_service_annotation",
                            path=production_path,
                            detail="Spring service annotation",
                        ),
                    ),
                    override_provenance=OverrideProvenance(
                        source=".smc/classifications.yaml",
                        reason="approved during review",
                        author="architecture",
                    ),
                ),
            ),
        )
        relationships = (
            ArtifactRelationship(
                source_id="artifact-production",
                target_id="artifact-mock",
                kind=RelationshipKind.IMPORTS,
                confidence=0.8,
                reason="static import",
            ),
        )
        fingerprints = (
            SourceFingerprint(
                schema_version=FINGERPRINT_SCHEMA_VERSION,
                path=production_path,
                algorithm=FingerprintAlgorithm.SHA256,
                algorithm_version=FINGERPRINT_ALGORITHM_VERSION,
                digest="a" * 64,
                size_bytes=123,
            ),
        )
        stacks = (
            StackDetection(
                stack=StackIdentity.SPRING,
                status=StackDetectionStatus.DETECTED,
                reason="Spring evidence found",
                evidence=(
                    StackEvidence(
                        kind=StackEvidenceKind.ANNOTATION,
                        code="spring_service",
                        path=production_path,
                        detail="@Service annotation",
                    ),
                ),
            ),
            StackDetection(
                stack=StackIdentity.ANGULAR,
                status=StackDetectionStatus.DETECTED,
                reason="Angular evidence found",
                evidence=(
                    StackEvidence(
                        kind=StackEvidenceKind.MANIFEST,
                        code="angular_manifest",
                        path="angular.json",
                        detail="workspace manifest",
                    ),
                    StackEvidence(
                        kind=StackEvidenceKind.SOURCE_CONVENTION,
                        code="angular_component",
                        path="src/app/customer.component.ts",
                        detail="component suffix",
                    ),
                ),
            ),
        )
        warnings = (
            ParserWarning(
                path=production_path,
                code="late_warning",
                message="later location",
                line=10,
                column=2,
            ),
            ParserWarning(
                path=production_path,
                code="early_warning",
                message="earlier location",
                line=2,
                column=1,
            ),
        )
        skipped = (
            SkippedSourceReport(
                path="vendor/binary.dat",
                reason="binary_file",
                detail="binary content",
                size_bytes=42,
            ),
            SkippedSourceReport(
                path="generated/api.ts",
                reason="built_in_exclusion",
                detail="generated output",
            ),
        )
    return RepositoryAnalysisExport(
        repository=RepositoryDescriptor(id="repo-1", root=root.resolve(), commit_sha=commit_sha),
        snapshot=RepositoryScanSnapshot(
            scan=scan,
            artifacts=artifacts,
            relationships=relationships,
            fingerprints=fingerprints,
        ),
        stacks=stacks,
        parser_warnings=warnings,
        skipped_sources=skipped,
    )


def _reordered_analysis(analysis: RepositoryAnalysisExport) -> RepositoryAnalysisExport:
    return analysis.model_copy(
        update={
            "snapshot": analysis.snapshot.model_copy(
                update={
                    "artifacts": tuple(reversed(analysis.snapshot.artifacts)),
                    "relationships": tuple(reversed(analysis.snapshot.relationships)),
                    "fingerprints": tuple(reversed(analysis.snapshot.fingerprints)),
                }
            ),
            "stacks": tuple(reversed(analysis.stacks)),
            "parser_warnings": tuple(reversed(analysis.parser_warnings)),
            "skipped_sources": tuple(reversed(analysis.skipped_sources)),
        }
    )


def _bytes_by_name(directory: Path) -> dict[str, bytes]:
    return {name: (directory / name).read_bytes() for name in MANIFEST_FILENAMES}


def timezone_plus_two() -> timezone:
    return timezone(timedelta(hours=2))
