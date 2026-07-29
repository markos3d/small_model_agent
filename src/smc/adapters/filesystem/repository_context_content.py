from __future__ import annotations

import stat
from pathlib import Path

from smc.application.ports.repository_context_content import (
    RepositoryContextContent,
    RepositoryContextContentFailure,
    RepositoryContextContentReadResult,
)
from smc.domain.context_input import RepositoryContextInputLoadFailureCode


class FilesystemRepositoryContextContentReader:
    """Resolve and read planned UTF-8 files beneath one repository root."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve(strict=True)
        if not self._root.is_dir():
            raise ValueError(f"repository root is not a directory: {root}")

    def read(self, relative_path: str) -> RepositoryContextContentReadResult:
        if not _is_normalized_repository_path(relative_path):
            return _failure(
                relative_path,
                RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE,
            )

        logical_path = self._root.joinpath(*relative_path.split("/"))
        try:
            resolved_path = logical_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.MISSING_INPUT)
        except (OSError, RuntimeError):
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.UNREADABLE_INPUT)

        if not resolved_path.is_relative_to(self._root):
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.REPOSITORY_ESCAPE)
        if resolved_path.relative_to(self._root).as_posix() != relative_path:
            return _failure(
                relative_path,
                RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE,
            )
        try:
            before = _file_identity(resolved_path)
            if not stat.S_ISREG(before[0]):
                return _failure(
                    relative_path,
                    RepositoryContextInputLoadFailureCode.NON_FILE_INPUT,
                )
            content_bytes = resolved_path.read_bytes()
            after = _file_identity(resolved_path)
            after_resolved = resolved_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.CHANGED_INPUT)
        except (OSError, RuntimeError):
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.UNREADABLE_INPUT)

        if (
            before != after
            or len(content_bytes) != after[3]
            or after_resolved != resolved_path
            or not after_resolved.is_relative_to(self._root)
        ):
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.CHANGED_INPUT)
        try:
            text = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return _failure(relative_path, RepositoryContextInputLoadFailureCode.INVALID_UTF8)
        return RepositoryContextContent(relative_path=relative_path, text=text)


def _is_normalized_repository_path(relative_path: str) -> bool:
    parts = relative_path.split("/")
    return (
        bool(relative_path)
        and "\\" not in relative_path
        and not relative_path.startswith("/")
        and all(part not in {"", ".", ".."} for part in parts)
    )


def _file_identity(path: Path) -> tuple[int, int, int, int, int]:
    file_stat = path.stat()
    return (
        file_stat.st_mode,
        file_stat.st_dev,
        file_stat.st_ino,
        file_stat.st_size,
        file_stat.st_mtime_ns,
    )


def _failure(
    relative_path: str,
    failure: RepositoryContextInputLoadFailureCode,
) -> RepositoryContextContentFailure:
    return RepositoryContextContentFailure(relative_path=relative_path, failure=failure)
