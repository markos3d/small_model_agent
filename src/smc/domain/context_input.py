from __future__ import annotations

from enum import StrEnum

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


class RepositoryContextInputLoadFailureCode(StrEnum):
    """Closed failures produced while resolving one planned repository input."""

    REPOSITORY_ESCAPE = "repository_escape"
    INCONSISTENT_PATH_EVIDENCE = "inconsistent_path_evidence"
    MISSING_INPUT = "missing_input"
    NON_FILE_INPUT = "non_file_input"
    UNREADABLE_INPUT = "unreadable_input"
    INVALID_UTF8 = "invalid_utf8"
    CHANGED_INPUT = "changed_input"


class LoadedRepositoryContextInput(BaseModel):
    """Exact text loaded for one unchanged planned repository input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    planned_input: RepositoryContextInput
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    content: str

    @model_validator(mode="after")
    def validate_loaded_input(self) -> LoadedRepositoryContextInput:
        expected = loaded_repository_context_input(self.planned_input, self.content)
        if self != expected:
            raise ValueError("loaded input must preserve its planned metadata unchanged")
        return self


class LoadedRepositoryContextInputs(BaseModel):
    """Ordered full-content inputs over one successful metadata-only plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_plan: RepositoryContextInputPlan
    outcome: RetrievalTraceOutcomeCode
    loaded_inputs: tuple[LoadedRepositoryContextInput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()

    @model_validator(mode="after")
    def validate_loaded_inputs(self) -> LoadedRepositoryContextInputs:
        if self.outcome is not self.source_plan.outcome:
            raise ValueError("loaded-input outcome must preserve the plan outcome")
        planned_inputs = tuple(item.planned_input for item in self.loaded_inputs)
        if planned_inputs != self.source_plan.planned_inputs:
            raise ValueError("loaded inputs must preserve planned input order and identity")
        if self.excluded_candidates != self.source_plan.excluded_candidates:
            raise ValueError("loaded inputs must preserve every hard-filter exclusion unchanged")
        return self


class RepositoryContextInputLoadingFailure(BaseModel):
    """Deterministic closed failure for one planned repository input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_plan: RepositoryContextInputPlan
    failed_input: RepositoryContextInput
    failure: RepositoryContextInputLoadFailureCode

    @model_validator(mode="after")
    def validate_failed_input(self) -> RepositoryContextInputLoadingFailure:
        if self.failed_input not in self.source_plan.planned_inputs:
            raise ValueError("loading failure input must belong to the source plan")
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


def loaded_repository_context_input(
    planned_input: RepositoryContextInput,
    content: str,
) -> LoadedRepositoryContextInput:
    return LoadedRepositoryContextInput.model_construct(
        planned_input=planned_input,
        candidate_identity=planned_input.candidate_identity,
        provenance=planned_input.provenance,
        lexical_rank=planned_input.lexical_rank,
        inclusion_reason=planned_input.inclusion_reason,
        content=content,
    )
