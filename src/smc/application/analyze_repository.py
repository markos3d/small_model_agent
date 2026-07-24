"""Complete deterministic Phase 1 repository-analysis orchestration."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from smc.application.classify_artifacts import ArtifactClassifier
from smc.application.detect_repository_stacks import RepositoryStackDetector
from smc.application.dto import AnalyzeResult
from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.application.parse_sources import (
    IncrementalSourceParser,
    materialize_repository_artifacts,
)
from smc.application.ports.artifact_index import ArtifactIndexPort
from smc.application.ports.manifest_exporter import ManifestExporterPort
from smc.application.ports.source_parser import SourceParserPort
from smc.application.ports.source_repository import SourceRepositoryPort
from smc.domain.export import RepositoryAnalysisExport, SkippedSourceReport
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot, ScanRecord, ScanStatus

SCAN_SCHEMA_VERSION = 1


class AnalyzeRepository:
    """Compose scanning, incremental parsing, indexing, and manifest publication.

    Repository identity is supplied by the composition root. Scan identity uses
    the injected factory, whose production policy is a fresh UUID per attempt.
    """

    def __init__(
        self,
        *,
        repository: RepositoryDescriptor,
        source_repository: SourceRepositoryPort,
        parser_factory: Callable[[tuple[str, ...]], tuple[SourceParserPort, ...]],
        artifact_index: ArtifactIndexPort,
        manifest_exporter: ManifestExporterPort,
        manifest_destination: Path,
        clock: Callable[[], datetime],
        scan_id_factory: Callable[[], str],
    ) -> None:
        self._repository = repository
        self._source_repository = source_repository
        self._parser_factory = parser_factory
        self._artifact_index = artifact_index
        self._manifest_exporter = manifest_exporter
        self._manifest_destination = manifest_destination
        self._clock = clock
        self._scan_id_factory = scan_id_factory

    def execute(self) -> AnalyzeResult:
        started_at = _aware_time(self._clock(), label="scan start")
        scan_id = self._scan_id_factory()
        if not scan_id:
            raise ValueError("scan identity must not be empty")

        self._artifact_index.initialize()
        previous_fingerprints = self._artifact_index.load_active_fingerprints(self._repository.id)
        previous_results = self._artifact_index.load_latest_completed_parse_results(
            self._repository.id
        )

        source_scan = self._source_repository.scan()
        plan = IncrementalFingerprintPlanner().plan(source_scan, previous_fingerprints)
        protected_paths = tuple(document.relative_path for document in source_scan.documents)
        parsers = self._parser_factory(protected_paths)
        parsed = IncrementalSourceParser().run(plan, parsers, previous_results)
        stacks = RepositoryStackDetector().detect(source_scan)
        classifications = ArtifactClassifier().classify(source_scan)
        artifacts = materialize_repository_artifacts(parsed, classifications)

        completed_at = _aware_time(self._clock(), label="scan completion")
        scan = ScanRecord(
            id=scan_id,
            repository_id=self._repository.id,
            started_at=started_at,
            completed_at=completed_at,
            status=ScanStatus.COMPLETED,
            schema_version=SCAN_SCHEMA_VERSION,
        )
        snapshot = RepositoryScanSnapshot(
            scan=scan,
            artifacts=artifacts,
            relationships=parsed.relationships,
            fingerprints=plan.fingerprints,
        )
        self._artifact_index.store_completed_scan(
            scan,
            snapshot.artifacts,
            snapshot.relationships,
            snapshot.fingerprints,
            parsed.file_results,
        )

        persisted = self._artifact_index.load_completed_scan(self._repository.id, scan.id)
        if persisted is None:
            raise RuntimeError("completed repository scan could not be reloaded from the index")
        if persisted != snapshot:
            raise RuntimeError("persisted repository scan differs from the completed scan")

        skipped_reports = tuple(
            SkippedSourceReport(
                path=item.relative_path,
                reason=item.reason.value,
                detail=item.detail,
                size_bytes=item.size_bytes,
            )
            for item in plan.skipped
        )
        try:
            exported = self._manifest_exporter.export(
                RepositoryAnalysisExport(
                    repository=self._repository,
                    snapshot=persisted,
                    stacks=stacks,
                    parser_warnings=parsed.warnings,
                    skipped_sources=skipped_reports,
                ),
                self._manifest_destination,
            )
        except Exception:
            self._artifact_index.discard_completed_scan(self._repository.id, scan.id)
            raise

        return AnalyzeResult(
            repository_id=self._repository.id,
            scan_id=scan.id,
            scan_status=scan.status,
            stacks=stacks,
            artifacts_by_role=dict(
                sorted(Counter(item.classification.role.value for item in artifacts).items())
            ),
            artifacts_by_quality=dict(
                sorted(Counter(item.classification.quality.value for item in artifacts).items())
            ),
            relationship_count=len(parsed.relationships),
            fingerprint_counts=dict(
                sorted(Counter(item.decision.value for item in plan.decisions).items())
            ),
            parser_warnings=parsed.warnings,
            skipped_sources=tuple(
                {
                    "path": item.path,
                    "reason": item.reason,
                    "detail": item.detail,
                    "size_bytes": item.size_bytes,
                }
                for item in skipped_reports
            ),
            exported_manifest_paths=tuple(
                _repository_relative_export_path(path, self._repository.root) for path in exported
            ),
        )


def _aware_time(value: datetime, *, label: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} timestamp must be timezone-aware")
    return value


def _repository_relative_export_path(path: Path, root: Path) -> str:
    resolved_root = root.resolve()
    resolved_path = path.resolve()
    if not resolved_path.is_relative_to(resolved_root):
        raise ValueError("manifest exporter returned a path outside the repository")
    return resolved_path.relative_to(resolved_root).as_posix()
