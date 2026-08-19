"""Confined stable bounded reader for manually selected repository files."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from smc.application.ports.manual_selected_file_source import (
    ManualSelectedFileSourceContent,
    ManualSelectedFileSourceFailure,
    ManualSelectedFileSourceResult,
)
from smc.domain.benchmark_task import normalize_benchmark_artifact_paths
from smc.domain.manual_file_selection import (
    MANUAL_SELECTED_FILE_MAX_SIZE_BYTES,
    ManualFilesBaselineInputPreparationFailureReason,
)

type _FileIdentity = tuple[int, int, int, int, int]


class FilesystemManualSelectedFileSource:
    def __init__(self, repository_root: Path) -> None:
        self._root = repository_root.resolve(strict=True)
        if not self._root.is_dir():
            raise ValueError("manual file source requires a repository directory")

    def read(self, relative_path: str) -> ManualSelectedFileSourceResult:
        try:
            normalize_benchmark_artifact_paths((relative_path,))
        except ValueError:
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.REPOSITORY_ESCAPE,
            )
        logical = self._root.joinpath(*relative_path.split("/"))
        try:
            if logical.is_symlink():
                return _failure(
                    relative_path,
                    ManualFilesBaselineInputPreparationFailureReason.SYMLINK_INPUT,
                )
            resolved = logical.resolve(strict=True)
            if not resolved.is_relative_to(self._root) or resolved != logical:
                return _failure(
                    relative_path,
                    ManualFilesBaselineInputPreparationFailureReason.REPOSITORY_ESCAPE,
                )
            before = _identity(resolved)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(
                relative_path, ManualFilesBaselineInputPreparationFailureReason.MISSING_INPUT
            )
        except (OSError, RuntimeError):
            return _failure(
                relative_path, ManualFilesBaselineInputPreparationFailureReason.INACCESSIBLE_INPUT
            )
        if not stat.S_ISREG(before[0]):
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.NON_REGULAR_INPUT,
                before[3],
            )
        if before[3] > MANUAL_SELECTED_FILE_MAX_SIZE_BYTES:
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.INPUT_TOO_LARGE,
                before[3],
            )
        try:
            with resolved.open("rb") as source:
                opened_before = _stat_identity(os.fstat(source.fileno()))
                content = source.read(MANUAL_SELECTED_FILE_MAX_SIZE_BYTES + 1)
                opened_after = _stat_identity(os.fstat(source.fileno()))
            after = _identity(resolved)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.CHANGED_DURING_READ,
            )
        except OSError:
            return _failure(
                relative_path, ManualFilesBaselineInputPreparationFailureReason.INACCESSIBLE_INPUT
            )
        if before != opened_before or opened_before != opened_after or opened_after != after:
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.CHANGED_DURING_READ,
                after[3],
            )
        if len(content) > MANUAL_SELECTED_FILE_MAX_SIZE_BYTES:
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.INPUT_TOO_LARGE,
                len(content),
            )
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            return _failure(
                relative_path,
                ManualFilesBaselineInputPreparationFailureReason.INVALID_UTF8,
                len(content),
            )
        return ManualSelectedFileSourceContent(
            relative_path=relative_path,
            maximum_size_bytes=MANUAL_SELECTED_FILE_MAX_SIZE_BYTES,
            document_bytes=content,
            text=text,
        )


def _identity(path: Path) -> _FileIdentity:
    return _stat_identity(path.stat(follow_symlinks=False))


def _stat_identity(value: os.stat_result) -> _FileIdentity:
    return (value.st_mode, value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)


def _failure(
    path: str,
    reason: ManualFilesBaselineInputPreparationFailureReason,
    size: int | None = None,
) -> ManualSelectedFileSourceFailure:
    return ManualSelectedFileSourceFailure(path, reason, size)
