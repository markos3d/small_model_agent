from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.application.analyze_repository import AnalyzeRepository
from smc.application.ports.source_parser import SourceParserPort
from smc.domain.export import RepositoryAnalysisExport
from smc.domain.repository import RepositoryDescriptor


class _FailingExporter:
    def export(self, analysis: RepositoryAnalysisExport, destination: Path) -> tuple[Path, ...]:
        del analysis, destination
        raise OSError("forced export failure")


def test_export_failure_discards_unpublished_completed_scan(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    (root / ".smc").mkdir(parents=True)
    index = SQLiteArtifactIndex(root / ".smc/smc.db")
    times = iter(
        (
            datetime(2026, 7, 25, 10, 0, tzinfo=UTC),
            datetime(2026, 7, 25, 10, 0, tzinfo=UTC) + timedelta(seconds=1),
        )
    )

    service = AnalyzeRepository(
        repository=RepositoryDescriptor(id="repo-test", root=root),
        source_repository=FilesystemSourceRepository(root),
        parser_factory=lambda paths: _no_parsers(paths),
        artifact_index=index,
        manifest_exporter=_FailingExporter(),
        manifest_destination=root / ".smc",
        clock=lambda: next(times),
        scan_id_factory=lambda: "scan-unpublished",
    )

    with pytest.raises(OSError, match="forced export failure"):
        service.execute()

    assert index.load_latest_completed_scan("repo-test") is None
    assert index.load_active_fingerprints("repo-test") == ()
    assert index.load_completed_scan_history("repo-test") == ()


def _no_parsers(paths: tuple[str, ...]) -> tuple[SourceParserPort, ...]:
    assert paths == ()
    return ()
