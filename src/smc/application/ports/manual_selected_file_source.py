"""Read-only source seam for explicitly selected repository files."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.manual_file_selection import ManualFilesBaselineInputPreparationFailureReason


@dataclass(frozen=True)
class ManualSelectedFileSourceContent:
    relative_path: str
    maximum_size_bytes: int
    document_bytes: bytes
    text: str


@dataclass(frozen=True)
class ManualSelectedFileSourceFailure:
    relative_path: str
    reason: ManualFilesBaselineInputPreparationFailureReason
    observed_size_bytes: int | None = None


type ManualSelectedFileSourceResult = (
    ManualSelectedFileSourceContent | ManualSelectedFileSourceFailure
)


class ManualSelectedFileSourcePort(Protocol):
    def read(self, relative_path: str) -> ManualSelectedFileSourceResult: ...
