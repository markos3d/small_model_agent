"""Read-only construction of safe deterministic retrieval failure outputs."""

from __future__ import annotations

from dataclasses import dataclass

from smc.domain.retrieval_candidate import RetrievalCandidateIdentity
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
    RepositoryCandidateRetrievalFailureEvidence,
    RetrievalFailureOutcomeCode,
    RetrievalFailureReasonCode,
    retrieval_failure_contract,
)


@dataclass(frozen=True)
class ExplainRepositoryCandidateRetrievalFailureRequest:
    reason: RetrievalFailureReasonCode
    candidate_identity: RetrievalCandidateIdentity | None = None
    repository_relative_paths: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        has_evidence = self.candidate_identity is not None or bool(self.repository_relative_paths)
        if has_evidence and (self.candidate_identity is None or not self.repository_relative_paths):
            raise ValueError(
                "retrieval failure evidence requires identity and repository-relative paths"
            )


class DeterministicRepositoryCandidateRetrievalFailureExplainer:
    """Expose a closed failure projection without retaining exception details."""

    def explain(
        self,
        request: ExplainRepositoryCandidateRetrievalFailureRequest,
    ) -> RepositoryCandidateRetrievalFailure:
        failure, stage, explanation = retrieval_failure_contract(request.reason)
        evidence = (
            RepositoryCandidateRetrievalFailureEvidence(
                candidate_identity=request.candidate_identity,
                repository_relative_paths=tuple(sorted(request.repository_relative_paths)),
            )
            if request.candidate_identity is not None
            else None
        )
        return RepositoryCandidateRetrievalFailure(
            outcome=RetrievalFailureOutcomeCode.FAILED,
            failure=failure,
            stage=stage,
            reason=request.reason,
            explanation=explanation,
            evidence=evidence,
        )
