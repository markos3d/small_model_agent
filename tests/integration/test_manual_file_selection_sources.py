from __future__ import annotations

from pathlib import Path

import pytest

from smc.adapters.filesystem.manual_file_selection_manifest_loader import (
    ExplicitPathManualFileSelectionManifestLoader,
)
from smc.adapters.filesystem.manual_selected_file_source import (
    FilesystemManualSelectedFileSource,
)
from smc.application.ports.manual_selected_file_source import (
    ManualSelectedFileSourceContent,
    ManualSelectedFileSourceFailure,
)
from smc.domain.manual_file_selection import (
    MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES,
    ManualFilesBaselineInputPreparationFailureReason,
    ManualFileSelectionManifestLoadFailure,
    ManualFileSelectionManifestLoadFailureReason,
)


def test_manifest_loader_bounds_explicit_input(tmp_path: Path) -> None:
    missing = ExplicitPathManualFileSelectionManifestLoader().load(
        (tmp_path / "missing.json").resolve()
    )
    assert isinstance(missing, ManualFileSelectionManifestLoadFailure)
    assert missing.reason is ManualFileSelectionManifestLoadFailureReason.MISSING_FILE

    large_path = tmp_path / "large.json"
    large_path.write_bytes(b"x" * (MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES + 1))
    large = ExplicitPathManualFileSelectionManifestLoader().load(large_path.resolve())
    assert isinstance(large, ManualFileSelectionManifestLoadFailure)
    assert large.reason is ManualFileSelectionManifestLoadFailureReason.FILE_TOO_LARGE


def test_manual_source_reads_exact_nested_file_and_rejects_unsafe_inputs(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "src/A.java"
    source_path.parent.mkdir()
    source_path.write_bytes(b"class A {}\n")
    reader = FilesystemManualSelectedFileSource(tmp_path)

    success = reader.read("src/A.java")
    assert isinstance(success, ManualSelectedFileSourceContent)
    assert success.document_bytes == b"class A {}\n"
    assert success.text == "class A {}\n"

    missing = reader.read("src/Missing.java")
    assert isinstance(missing, ManualSelectedFileSourceFailure)
    assert missing.reason is ManualFilesBaselineInputPreparationFailureReason.MISSING_INPUT

    escape = reader.read("../outside.java")
    assert isinstance(escape, ManualSelectedFileSourceFailure)
    assert escape.reason is ManualFilesBaselineInputPreparationFailureReason.REPOSITORY_ESCAPE


@pytest.mark.skipif(not hasattr(Path, "symlink_to"), reason="symlinks are unavailable")
def test_manual_source_rejects_symlink(tmp_path: Path) -> None:
    target = tmp_path / "target.ts"
    target.write_text("content", encoding="utf-8")
    link = tmp_path / "link.ts"
    try:
        link.symlink_to(target)
    except OSError as error:
        pytest.skip(f"symlink creation unavailable: {error}")
    result = FilesystemManualSelectedFileSource(tmp_path).read("link.ts")
    assert isinstance(result, ManualSelectedFileSourceFailure)
    assert result.reason is ManualFilesBaselineInputPreparationFailureReason.SYMLINK_INPUT
