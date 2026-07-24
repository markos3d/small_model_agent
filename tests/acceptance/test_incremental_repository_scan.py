from pathlib import Path

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.application.ports.source_repository import SourceSkipReason
from smc.domain.fingerprint import IncrementalDecisionKind


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_incremental_scan_uses_only_protected_readable_sources(tmp_path: Path) -> None:
    _write(tmp_path / ".gitignore", "ignored.ts\n")
    _write(tmp_path / "ignored.ts", "ignored")
    _write(tmp_path / "source.ts", "first")
    _write(tmp_path / "oversized.ts", "x" * 100)
    (tmp_path / "binary.dat").write_bytes(b"text\x00binary")
    (tmp_path / "invalid.txt").write_bytes(b"prefix\xff")
    repository = FilesystemSourceRepository(tmp_path, max_file_size_bytes=64)
    planner = IncrementalFingerprintPlanner()

    initial = planner.plan(repository.scan())
    unchanged = planner.plan(repository.scan(), initial.fingerprints)
    repeated = planner.plan(repository.scan(), initial.fingerprints)

    assert [fingerprint.path for fingerprint in initial.fingerprints] == [
        ".gitignore",
        "source.ts",
    ]
    assert {skipped.reason for skipped in initial.skipped} == {
        SourceSkipReason.GITIGNORE,
        SourceSkipReason.FILE_TOO_LARGE,
        SourceSkipReason.BINARY_FILE,
        SourceSkipReason.INVALID_UTF8,
    }
    assert unchanged == repeated
    assert unchanged.documents_to_parse == ()
    assert all(
        decision.decision is IncrementalDecisionKind.UNCHANGED for decision in unchanged.decisions
    )


def test_incremental_scan_selects_changed_and_new_files_and_reports_deletion(
    tmp_path: Path,
) -> None:
    _write(tmp_path / "changed.ts", "before")
    _write(tmp_path / "deleted.ts", "delete me")
    repository = FilesystemSourceRepository(tmp_path)
    planner = IncrementalFingerprintPlanner()
    initial = planner.plan(repository.scan())

    _write(tmp_path / "changed.ts", "after")
    _write(tmp_path / "new.ts", "new")
    (tmp_path / "deleted.ts").unlink()
    updated = planner.plan(repository.scan(), initial.fingerprints)

    decisions = {decision.path: decision.decision for decision in updated.decisions}
    assert decisions == {
        "changed.ts": IncrementalDecisionKind.CHANGED,
        "deleted.ts": IncrementalDecisionKind.DELETED,
        "new.ts": IncrementalDecisionKind.NEW,
    }
    assert [document.relative_path for document in updated.documents_to_parse] == [
        "changed.ts",
        "new.ts",
    ]
