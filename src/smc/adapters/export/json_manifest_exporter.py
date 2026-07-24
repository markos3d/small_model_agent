from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from smc.domain.artifact import RepositoryArtifact
from smc.domain.export import MANIFEST_SCHEMA_VERSION, RepositoryAnalysisExport
from smc.domain.relationship import ArtifactRelationship

MANIFEST_FILENAMES = (
    "repository.json",
    "artifacts.jsonl",
    "graph.json",
    "scan-report.json",
    "fingerprints.json",
)


class JsonManifestExporter:
    """Export Phase 1 manifests as canonical UTF-8/LF JSON.

    JSON documents use two-space indentation, lexicographically sorted keys and
    one trailing LF. JSONL uses compact, sorted-key objects and one LF per record.
    The first JSONL record is always manifest metadata, including for empty scans.
    """

    def export(
        self,
        analysis: RepositoryAnalysisExport,
        destination: Path,
    ) -> tuple[Path, ...]:
        validated = RepositoryAnalysisExport.model_validate(analysis.model_dump())
        payloads = _serialize_manifest_set(validated)
        export_directory = _prepare_destination(destination)
        final_paths = tuple(export_directory / name for name in MANIFEST_FILENAMES)
        _validate_final_paths(export_directory, final_paths)
        _replace_manifest_set(export_directory, final_paths, payloads)
        return final_paths


def _serialize_manifest_set(analysis: RepositoryAnalysisExport) -> Mapping[str, bytes]:
    scan = analysis.snapshot.scan
    if scan.started_at.tzinfo is None or scan.completed_at is None:
        raise ValueError("exported scan timestamps must be timezone-aware and complete")
    if scan.completed_at.tzinfo is None:
        raise ValueError("exported scan timestamps must be timezone-aware and complete")

    artifacts = tuple(sorted(analysis.snapshot.artifacts, key=_artifact_key))
    relationships = tuple(sorted(analysis.snapshot.relationships, key=_relationship_key))
    fingerprints = tuple(sorted(analysis.snapshot.fingerprints, key=lambda item: item.path))
    stacks = tuple(sorted(analysis.stacks, key=lambda item: item.stack.value))
    warnings = tuple(
        sorted(
            analysis.parser_warnings,
            key=lambda item: (
                item.path,
                item.line or 0,
                item.column or 0,
                item.code,
                item.message,
            ),
        )
    )
    skipped = tuple(
        sorted(
            analysis.skipped_sources,
            key=lambda item: (
                item.path,
                item.reason,
                item.detail,
                item.size_bytes if item.size_bytes is not None else -1,
            ),
        )
    )

    identity = {
        "repository_id": analysis.repository.id,
        "scan_id": scan.id,
    }
    repository = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        **identity,
        "repository_commit_sha": analysis.repository.commit_sha,
        "scan": _scan_metadata(analysis),
        "stacks": [_stack_value(stack) for stack in stacks],
        "summary": {
            "artifact_count": len(artifacts),
            "artifacts_by_quality": _counts(
                artifact.classification.quality.value for artifact in artifacts
            ),
            "artifacts_by_role": _counts(
                artifact.classification.role.value for artifact in artifacts
            ),
            "artifacts_by_type": _counts(artifact.artifact_type for artifact in artifacts),
            "fingerprint_count": len(fingerprints),
            "parser_warning_count": len(warnings),
            "relationship_count": len(relationships),
            "relationships_by_kind": _counts(
                relationship.kind.value for relationship in relationships
            ),
            "skipped_source_count": len(skipped),
        },
    }
    artifact_records: list[dict[str, Any]] = [
        {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "record_type": "manifest",
            **identity,
            "artifact_count": len(artifacts),
        }
    ]
    artifact_records.extend(_artifact_value(artifact, identity) for artifact in artifacts)
    graph = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        **identity,
        "relationships": [_relationship_value(item) for item in relationships],
    }
    report = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        **identity,
        "scan": _scan_metadata(analysis),
        "artifact_counts": {
            "total": len(artifacts),
            "by_quality": _counts(artifact.classification.quality.value for artifact in artifacts),
            "by_role": _counts(artifact.classification.role.value for artifact in artifacts),
            "by_type": _counts(artifact.artifact_type for artifact in artifacts),
        },
        "relationship_counts": {
            "total": len(relationships),
            "by_kind": _counts(item.kind.value for item in relationships),
        },
        "parser_warnings": [
            {
                "path": item.path,
                "code": item.code,
                "message": item.message,
                "line": item.line,
                "column": item.column,
            }
            for item in warnings
        ],
        "skipped_sources": [
            {
                "path": item.path,
                "reason": item.reason,
                "detail": item.detail,
                "size_bytes": item.size_bytes,
            }
            for item in skipped
        ],
        "stacks": [_stack_value(stack) for stack in stacks],
        "classification_overrides": [
            {
                "artifact_id": artifact.id,
                "path": artifact.path,
                "role": artifact.classification.role.value,
                "quality": artifact.classification.quality.value,
                "confidence": artifact.classification.confidence,
                "provenance": artifact.classification.override_provenance.model_dump(mode="json"),
            }
            for artifact in artifacts
            if artifact.classification.override_provenance is not None
        ],
    }
    fingerprint_manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        **identity,
        "fingerprints": [
            {
                "fingerprint_schema_version": item.schema_version,
                "path": item.path,
                "algorithm": item.algorithm.value,
                "algorithm_version": item.algorithm_version,
                "digest": item.digest,
                "size_bytes": item.size_bytes,
            }
            for item in fingerprints
        ],
    }
    return {
        "repository.json": _json_bytes(repository),
        "artifacts.jsonl": _jsonl_bytes(artifact_records),
        "graph.json": _json_bytes(graph),
        "scan-report.json": _json_bytes(report),
        "fingerprints.json": _json_bytes(fingerprint_manifest),
    }


def _scan_metadata(analysis: RepositoryAnalysisExport) -> dict[str, Any]:
    scan = analysis.snapshot.scan
    assert scan.completed_at is not None
    return {
        "id": scan.id,
        "repository_id": scan.repository_id,
        "schema_version": scan.schema_version,
        "status": scan.status.value,
        "started_at": _timestamp(scan.started_at),
        "completed_at": _timestamp(scan.completed_at),
    }


def _artifact_value(artifact: RepositoryArtifact, identity: Mapping[str, str]) -> dict[str, Any]:
    classification = artifact.classification
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "record_type": "artifact",
        **identity,
        "artifact_id": artifact.id,
        "path": artifact.path,
        "language": artifact.language,
        "artifact_type": artifact.artifact_type,
        "symbols": list(artifact.symbols),
        "classification": {
            "role": classification.role.value,
            "quality": classification.quality.value,
            "confidence": classification.confidence,
            "reasons": [
                {
                    "code": reason.code,
                    "path": reason.path,
                    "detail": reason.detail,
                }
                for reason in classification.reasons
            ],
            "override_provenance": (
                classification.override_provenance.model_dump(mode="json")
                if classification.override_provenance is not None
                else None
            ),
        },
    }


def _relationship_value(relationship: ArtifactRelationship) -> dict[str, Any]:
    return {
        "source_artifact_id": relationship.source_id,
        "target_artifact_id": relationship.target_id,
        "kind": relationship.kind.value,
        "confidence": relationship.confidence,
        "reason": relationship.reason,
    }


def _stack_value(stack: Any) -> dict[str, Any]:
    evidence = sorted(
        stack.evidence,
        key=lambda item: (item.kind.value, item.code, item.path, item.detail),
    )
    return {
        "stack": stack.stack.value,
        "status": stack.status.value,
        "reason": stack.reason,
        "evidence": [
            {
                "kind": item.kind.value,
                "code": item.code,
                "path": item.path,
                "detail": item.detail,
            }
            for item in evidence
        ],
    }


def _counts(values: Iterable[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for value in sorted(values):
        result[value] = result.get(value, 0) + 1
    return result


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")


def _jsonl_bytes(records: Iterable[object]) -> bytes:
    return "".join(
        json.dumps(
            record,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
        for record in records
    ).encode("utf-8")


def _artifact_key(artifact: RepositoryArtifact) -> tuple[str, str, str]:
    return (artifact.path, artifact.artifact_type, artifact.id)


def _relationship_key(
    relationship: ArtifactRelationship,
) -> tuple[str, str, str, str, float]:
    return (
        relationship.source_id,
        relationship.kind.value,
        relationship.target_id,
        relationship.reason,
        relationship.confidence,
    )


def _prepare_destination(destination: Path) -> Path:
    if ".." in destination.parts:
        raise ValueError("manifest destination must not contain parent traversal")
    candidate = destination.absolute()
    _reject_symlink_components(candidate)
    if candidate.exists() and not candidate.is_dir():
        raise ValueError("manifest destination must be a directory")
    candidate.mkdir(parents=True, exist_ok=True)
    _reject_symlink_components(candidate)
    return candidate.resolve(strict=True)


def _reject_symlink_components(path: Path) -> None:
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        if current.exists() and _is_link_like(current):
            raise ValueError(f"manifest destination must not contain symlinks: {current}")


def _validate_final_paths(destination: Path, final_paths: tuple[Path, ...]) -> None:
    for path in final_paths:
        if path.parent != destination:
            raise ValueError("manifest output path escapes the explicit destination")
        if _is_link_like(path):
            raise ValueError(f"manifest output must not replace a symlink: {path.name}")
        if path.exists() and not path.is_file():
            raise ValueError(f"manifest output must be a regular file: {path.name}")


def _is_link_like(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _replace_manifest_set(
    destination: Path,
    final_paths: tuple[Path, ...],
    payloads: Mapping[str, bytes],
) -> None:
    temporary: dict[Path, Path] = {}
    backups: dict[Path, Path] = {}
    installed: list[Path] = []
    try:
        for final_path in final_paths:
            temporary[final_path] = _write_temporary(
                destination, final_path.name, payloads[final_path.name]
            )
        for final_path in final_paths:
            if final_path.exists():
                backup = _reserve_temporary_path(destination, f"{final_path.name}.backup")
                os.replace(final_path, backup)
                backups[final_path] = backup
        for final_path in final_paths:
            os.replace(temporary[final_path], final_path)
            installed.append(final_path)
    except Exception:
        for final_path in reversed(installed):
            if final_path.exists():
                final_path.unlink()
        for final_path, backup in backups.items():
            if backup.exists():
                os.replace(backup, final_path)
        raise
    finally:
        for path in (*temporary.values(), *backups.values()):
            if path.exists():
                path.unlink()


def _write_temporary(destination: Path, label: str, payload: bytes) -> Path:
    descriptor, name = tempfile.mkstemp(prefix=f".smc-{label}-", dir=destination)
    path = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        with suppress(OSError):
            os.close(descriptor)
        if path.exists():
            path.unlink()
        raise
    return path


def _reserve_temporary_path(destination: Path, label: str) -> Path:
    descriptor, name = tempfile.mkstemp(prefix=f".smc-{label}-", dir=destination)
    os.close(descriptor)
    return Path(name)
