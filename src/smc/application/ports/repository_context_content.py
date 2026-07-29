from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.context_input import RepositoryContextInputLoadFailureCode


@dataclass(frozen=True)
class RepositoryContextContent:
    """Repository-relative path evidence and exact UTF-8 text returned by a reader."""

    relative_path: str
    text: str


@dataclass(frozen=True)
class RepositoryContextContentFailure:
    """Closed adapter failure without host-dependent exception details."""

    relative_path: str
    failure: RepositoryContextInputLoadFailureCode


type RepositoryContextContentReadResult = RepositoryContextContent | RepositoryContextContentFailure


class RepositoryContextContentPort(Protocol):
    def read(self, relative_path: str) -> RepositoryContextContentReadResult: ...
