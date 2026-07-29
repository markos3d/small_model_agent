from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.retrieval_candidate import (
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateExplanationOutput,
    RetrievalExplanationReasonCode,
)
from smc.domain.retrieval_selection import RepositoryCandidateSelection
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode


class RepositoryContextInput(BaseModel):
    """Metadata-only input projected from one selected repository candidate."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode

    @model_validator(mode="after")
    def validate_inclusion(self) -> RepositoryContextInput:
        if self.inclusion_reason is not RetrievalExplanationReasonCode.LEXICAL_RANK_PRESERVED:
            raise ValueError("repository context inputs require the selected inclusion reason")
        return self


class RepositoryContextInputPlan(BaseModel):
    """Ordered metadata-only inputs over one successful candidate selection."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_selection: RepositoryCandidateSelection
    outcome: RetrievalTraceOutcomeCode
    planned_inputs: tuple[RepositoryContextInput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()

    @model_validator(mode="after")
    def validate_plan(self) -> RepositoryContextInputPlan:
        if self.outcome is not self.source_selection.outcome:
            raise ValueError("context-input plan outcome must preserve the selection outcome")

        expected_inputs = tuple(
            repository_context_input(candidate)
            for candidate in self.source_selection.selected_ranked_candidates
        )
        if self.planned_inputs != expected_inputs:
            raise ValueError(
                "planned inputs must preserve selected lexical rank order and provenance"
            )
        if self.excluded_candidates != self.source_selection.excluded_candidates:
            raise ValueError(
                "context-input plan must preserve every hard-filter exclusion unchanged"
            )
        return self


def repository_context_input(
    candidate: RepositoryCandidateExplanationOutput,
) -> RepositoryContextInput:
    decision = candidate.decision
    ranked_candidate = decision.score_decision.filter_decision.candidate
    if decision.rank is None:
        raise ValueError("planned context inputs require selected ranked candidates")
    return RepositoryContextInput(
        candidate_identity=ranked_candidate.identity,
        provenance=ranked_candidate.provenance,
        lexical_rank=decision.rank,
        inclusion_reason=candidate.reason,
    )
