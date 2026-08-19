"""Confined stable filesystem reader for repository-root AGENTS.md."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from smc.application.ports.agents_md_source import (
    AgentsMdSourceContent,
    AgentsMdSourceFailure,
    AgentsMdSourceReadResult,
)
from smc.domain.agents_md_baseline_input_preparation import (
    CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
    CANONICAL_AGENTS_MD_PATH,
    AgentsMdBaselineInputPreparationFailureReason,
)

type _FileIdentity = tuple[int, int, int, int, int]


class FilesystemAgentsMdSource:
    def __init__(self, repository_root: Path) -> None:
        self._root = repository_root.resolve(strict=True)
        if not self._root.is_dir():
            raise ValueError("AGENTS.md source requires a repository directory")

    def read(self) -> AgentsMdSourceReadResult:
        path = self._root / CANONICAL_AGENTS_MD_PATH
        try:
            if path.is_symlink():
                return _failure(AgentsMdBaselineInputPreparationFailureReason.NON_REGULAR_INPUT)
            before = _file_identity(path)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(AgentsMdBaselineInputPreparationFailureReason.MISSING_INPUT)
        except OSError:
            return _failure(AgentsMdBaselineInputPreparationFailureReason.INACCESSIBLE_INPUT)
        if not stat.S_ISREG(before[0]):
            return _failure(
                AgentsMdBaselineInputPreparationFailureReason.NON_REGULAR_INPUT,
                before[3],
            )
        if before[3] > CANONICAL_AGENTS_MD_MAX_SIZE_BYTES:
            return _failure(
                AgentsMdBaselineInputPreparationFailureReason.INPUT_TOO_LARGE,
                before[3],
            )
        try:
            with path.open("rb") as source:
                opened_before = _stat_identity(os.fstat(source.fileno()))
                content = source.read(CANONICAL_AGENTS_MD_MAX_SIZE_BYTES + 1)
                opened_after = _stat_identity(os.fstat(source.fileno()))
            after = _file_identity(path)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(AgentsMdBaselineInputPreparationFailureReason.CHANGED_DURING_READ)
        except OSError:
            return _failure(AgentsMdBaselineInputPreparationFailureReason.INACCESSIBLE_INPUT)
        if before != opened_before or opened_before != opened_after or opened_after != after:
            return _failure(
                AgentsMdBaselineInputPreparationFailureReason.CHANGED_DURING_READ,
                after[3],
            )
        if len(content) > CANONICAL_AGENTS_MD_MAX_SIZE_BYTES:
            return _failure(
                AgentsMdBaselineInputPreparationFailureReason.INPUT_TOO_LARGE,
                len(content),
            )
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            return _failure(
                AgentsMdBaselineInputPreparationFailureReason.INVALID_UTF8,
                len(content),
            )
        return AgentsMdSourceContent(
            logical_path=CANONICAL_AGENTS_MD_PATH,
            maximum_size_bytes=CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
            document_bytes=content,
            text=text,
        )


def _file_identity(path: Path) -> _FileIdentity:
    return _stat_identity(path.stat(follow_symlinks=False))


def _stat_identity(value: os.stat_result) -> _FileIdentity:
    return (value.st_mode, value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)


def _failure(
    reason: AgentsMdBaselineInputPreparationFailureReason,
    observed_size_bytes: int | None = None,
) -> AgentsMdSourceFailure:
    return AgentsMdSourceFailure(
        reason=reason,
        logical_path=CANONICAL_AGENTS_MD_PATH,
        maximum_size_bytes=CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
        observed_size_bytes=observed_size_bytes,
    )
