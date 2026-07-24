from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class SourceEntry:
    relative_path: str
    absolute_path: Path
    size_bytes: int


@dataclass(frozen=True)
class SourceDocument:
    entry: SourceEntry
    text: str

    @property
    def relative_path(self) -> str:
        return self.entry.relative_path


class SourceSkipReason(StrEnum):
    BUILT_IN_EXCLUSION = "built_in_exclusion"
    GITIGNORE = "gitignore"
    SMCIGNORE = "smcignore"
    FILE_TOO_LARGE = "file_too_large"
    BINARY_FILE = "binary_file"
    INVALID_UTF8 = "invalid_utf8"
    SYMLINK_OUTSIDE_ROOT = "symlink_outside_root"
    SYMLINK_DISABLED = "symlink_disabled"
    SYMLINK_CYCLE = "symlink_cycle"
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class SkippedSource:
    relative_path: str
    reason: SourceSkipReason
    detail: str
    size_bytes: int | None = None


@dataclass(frozen=True)
class SourceScanResult:
    documents: tuple[SourceDocument, ...]
    skipped: tuple[SkippedSource, ...]


class SourceRepositoryPort(Protocol):
    def scan(self) -> SourceScanResult: ...

    def entries(self) -> Iterable[SourceEntry]: ...

    def read_text(self, entry: SourceEntry) -> str: ...
