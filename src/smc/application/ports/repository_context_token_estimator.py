from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.context_input import RepositoryContextTokenEstimatorIdentity
from smc.domain.retrieval_candidate import RetrievalCandidateIdentity


@dataclass(frozen=True)
class RepositoryContextTokenEstimateRequest:
    """Complete evidence supplied for one ordered loaded input."""

    candidate_identity: RetrievalCandidateIdentity
    relative_path: str
    input_order: int
    content: str


@dataclass(frozen=True)
class RepositoryContextTokenEstimate:
    """Estimator-returned evidence and its token estimate."""

    estimator_identity: RepositoryContextTokenEstimatorIdentity
    candidate_identity: RetrievalCandidateIdentity
    relative_path: str
    input_order: int
    content: str
    estimated_tokens: int | None


class RepositoryContextTokenEstimatorPort(Protocol):
    @property
    def identity(self) -> RepositoryContextTokenEstimatorIdentity: ...

    def estimate(
        self,
        request: RepositoryContextTokenEstimateRequest,
    ) -> RepositoryContextTokenEstimate: ...
