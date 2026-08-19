"""Stable bounded loader for one explicit manual-selection manifest."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from smc.application.decode_manual_file_selection_manifest import (
    DeterministicManualFileSelectionManifestDecoder,
)
from smc.domain.manual_file_selection import (
    CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_LOADER_V1,
    MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES,
    ManualFileSelectionManifestLoadFailure,
    ManualFileSelectionManifestLoadFailureReason,
    ManualFileSelectionManifestLoadResult,
    ManualFileSelectionManifestLoadSuccess,
)

type _FileIdentity = tuple[int, int, int, int, int]


class ExplicitPathManualFileSelectionManifestLoader:
    def __init__(self) -> None:
        self._decoder = DeterministicManualFileSelectionManifestDecoder()

    def load(self, source_path: Path) -> ManualFileSelectionManifestLoadResult:
        if not isinstance(source_path, Path) or not source_path.is_absolute():
            raise ValueError("manual selection loading requires an absolute pathlib.Path")
        try:
            resolved = source_path.resolve(strict=True)
            before = _identity(resolved)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(source_path, ManualFileSelectionManifestLoadFailureReason.MISSING_FILE)
        except (OSError, RuntimeError):
            return _failure(
                source_path, ManualFileSelectionManifestLoadFailureReason.INACCESSIBLE_FILE
            )
        if not stat.S_ISREG(before[0]):
            return _failure(
                source_path,
                ManualFileSelectionManifestLoadFailureReason.NON_REGULAR_FILE,
                before[3],
            )
        if before[3] > MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                ManualFileSelectionManifestLoadFailureReason.FILE_TOO_LARGE,
                before[3],
            )
        try:
            with resolved.open("rb") as source:
                opened_before = _stat_identity(os.fstat(source.fileno()))
                document_bytes = source.read(MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES + 1)
                opened_after = _stat_identity(os.fstat(source.fileno()))
            after = _identity(resolved)
            resolved_after = source_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError, OSError, RuntimeError):
            return _failure(
                source_path, ManualFileSelectionManifestLoadFailureReason.CHANGED_DURING_READ
            )
        if (
            before != opened_before
            or opened_before != opened_after
            or opened_after != after
            or resolved_after != resolved
            or len(document_bytes) != after[3]
        ):
            return _failure(
                source_path,
                ManualFileSelectionManifestLoadFailureReason.CHANGED_DURING_READ,
                after[3],
            )
        if len(document_bytes) > MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                ManualFileSelectionManifestLoadFailureReason.FILE_TOO_LARGE,
                len(document_bytes),
            )
        return ManualFileSelectionManifestLoadSuccess(
            loader_identity=CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_LOADER_V1,
            source_path=source_path,
            maximum_size_bytes=MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES,
            document_bytes=document_bytes,
            decoding_result=self._decoder.decode(document_bytes),
        )


def _identity(path: Path) -> _FileIdentity:
    return _stat_identity(path.stat())


def _stat_identity(value: os.stat_result) -> _FileIdentity:
    return (value.st_mode, value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)


def _failure(
    path: Path,
    reason: ManualFileSelectionManifestLoadFailureReason,
    size: int | None = None,
) -> ManualFileSelectionManifestLoadFailure:
    return ManualFileSelectionManifestLoadFailure(
        loader_identity=CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_LOADER_V1,
        reason=reason,
        source_path=path,
        maximum_size_bytes=MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES,
        observed_size_bytes=size,
    )
