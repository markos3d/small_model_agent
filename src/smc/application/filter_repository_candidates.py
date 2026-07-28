"""Deterministic hard filtering over generated repository-artifact candidates."""

from __future__ import annotations

from dataclasses import dataclass

from smc.domain.artifact import RepositoryArtifact
from smc.domain.policies import repository_artifact_hard_filter
from smc.domain.retrieval_candidate import (
    LexicalCandidateGenerationResult,
    LexicalRetrievalCandidate,
    RepositoryArtifactProvenance,
)
from smc.domain.retrieval_filter import (
    RepositoryCandidateFilterDecision,
    RepositoryCandidateFilterResult,
    candidate_filter_decision_sort_key,
)
from smc.domain.task_classification import TaskClassification


@dataclass(frozen=True)
class FilterRepositoryCandidatesRequest:
    classification: TaskClassification
    generation: LexicalCandidateGenerationResult
    artifacts: tuple[RepositoryArtifact, ...]

    def __post_init__(self) -> None:
        artifacts_by_id = {artifact.id: artifact for artifact in self.artifacts}
        if len(artifacts_by_id) != len(self.artifacts):
            raise ValueError("indexed artifacts must have unique identities")
        for candidate in self.generation.candidates:
            artifact = artifacts_by_id.get(candidate.identity.value)
            if artifact is None:
                raise ValueError(
                    f"candidate '{candidate.identity.value}' has no indexed repository artifact"
                )
            expected_provenance = RepositoryArtifactProvenance(
                path=artifact.path,
                artifact_type=artifact.artifact_type,
                language=artifact.language,
                symbols=artifact.symbols,
            )
            if candidate.provenance != expected_provenance:
                raise ValueError(
                    f"candidate '{candidate.identity.value}' provenance does not match its artifact"
                )


class DeterministicRepositoryCandidateFilter:
    """Apply centralized safety policy without scoring, ranking, or selection."""

    def filter(
        self,
        request: FilterRepositoryCandidatesRequest,
    ) -> RepositoryCandidateFilterResult:
        artifacts_by_id = {artifact.id: artifact for artifact in request.artifacts}
        decisions = tuple(
            sorted(
                (
                    _decision_for(
                        candidate,
                        artifacts_by_id[candidate.identity.value],
                        request.classification,
                    )
                    for candidate in request.generation.candidates
                ),
                key=candidate_filter_decision_sort_key,
            )
        )
        return RepositoryCandidateFilterResult(
            source_outcome=request.generation.outcome,
            decisions=decisions,
        )


def _decision_for(
    candidate: LexicalRetrievalCandidate,
    artifact: RepositoryArtifact,
    classification: TaskClassification,
) -> RepositoryCandidateFilterDecision:
    policy_decision = repository_artifact_hard_filter(artifact, classification)
    return RepositoryCandidateFilterDecision(
        candidate=candidate,
        disposition=policy_decision.disposition,
        reasons=policy_decision.reasons,
    )
