"""Read-only source seam for the repository-root AGENTS.md baseline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationFailureReason,
)


@dataclass(frozen=True)
class AgentsMdSourceContent:
    logical_path: str
    maximum_size_bytes: int
    document_bytes: bytes
    text: str


@dataclass(frozen=True)
class AgentsMdSourceFailure:
    reason: AgentsMdBaselineInputPreparationFailureReason
    logical_path: str
    maximum_size_bytes: int
    observed_size_bytes: int | None = None


type AgentsMdSourceReadResult = AgentsMdSourceContent | AgentsMdSourceFailure


class AgentsMdSourcePort(Protocol):
    def read(self) -> AgentsMdSourceReadResult: ...
