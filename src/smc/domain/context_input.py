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


class RepositoryContextTokenEstimatorIdentity(BaseModel):
    """Stable name and version of one deterministic token-estimation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


class RepositoryContextTokenEstimationFailureCode(StrEnum):
    """Closed evidence failures produced while estimating loaded inputs."""

    INCONSISTENT_ESTIMATOR_IDENTITY = "inconsistent_estimator_identity"
    INCONSISTENT_CANDIDATE_IDENTITY = "inconsistent_candidate_identity"
    INCONSISTENT_PATH_EVIDENCE = "inconsistent_path_evidence"
    INCONSISTENT_ORDER_EVIDENCE = "inconsistent_order_evidence"
    INCONSISTENT_CONTENT_EVIDENCE = "inconsistent_content_evidence"
    MISSING_ESTIMATE = "missing_estimate"
    NEGATIVE_ESTIMATE = "negative_estimate"
    INVALID_ESTIMATE = "invalid_estimate"


class EstimatedRepositoryContextInput(BaseModel):
    """Token estimate for one complete unchanged loaded repository input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    loaded_input: LoadedRepositoryContextInput
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    content: str
    input_order: int = Field(gt=0, strict=True)
    estimated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_estimated_input(self) -> EstimatedRepositoryContextInput:
        expected = estimated_repository_context_input(
            self.loaded_input,
            self.estimator_identity,
            self.input_order,
            self.estimated_tokens,
        )
        if self != expected:
            raise ValueError("estimated input must preserve its loaded input unchanged")
        return self


class EstimatedRepositoryContextInputs(BaseModel):
    """Ordered token estimates over one successful loaded-input result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_loaded_inputs: LoadedRepositoryContextInputs
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    outcome: RetrievalTraceOutcomeCode
    estimated_inputs: tuple[EstimatedRepositoryContextInput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()

    @model_validator(mode="after")
    def validate_estimated_inputs(self) -> EstimatedRepositoryContextInputs:
        if self.outcome is not self.source_loaded_inputs.outcome:
            raise ValueError("estimated-input outcome must preserve the loaded-input outcome")
        loaded_inputs = tuple(item.loaded_input for item in self.estimated_inputs)
        if loaded_inputs != self.source_loaded_inputs.loaded_inputs:
            raise ValueError("estimated inputs must preserve loaded input order and identity")
        if tuple(item.input_order for item in self.estimated_inputs) != tuple(
            range(1, len(self.estimated_inputs) + 1)
        ):
            raise ValueError("estimated inputs require contiguous one-based input order")
        if any(
            item.estimator_identity != self.estimator_identity for item in self.estimated_inputs
        ):
            raise ValueError("estimated inputs must use one estimator identity")
        if self.excluded_candidates != self.source_loaded_inputs.excluded_candidates:
            raise ValueError("estimated inputs must preserve every hard-filter exclusion unchanged")
        return self


class RepositoryContextBudgetOutcomeCode(StrEnum):
    """Closed budget-fit outcomes for total estimated repository input tokens."""

    WITHIN_BUDGET = "within_budget"
    EXCEEDS_BUDGET = "exceeds_budget"


class RepositoryContextInputTokenAccounting(BaseModel):
    """Total and budget fit for one unchanged successful estimated-input result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_estimated_inputs: EstimatedRepositoryContextInputs
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    outcome: RetrievalTraceOutcomeCode
    estimated_inputs: tuple[EstimatedRepositoryContextInput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()
    maximum_context_tokens: int = Field(gt=0, strict=True)
    total_estimated_tokens: int = Field(ge=0, strict=True)
    budget_outcome: RepositoryContextBudgetOutcomeCode
    remaining_tokens: int | None = Field(default=None, ge=0, strict=True)
    excess_tokens: int | None = Field(default=None, gt=0, strict=True)

    @model_validator(mode="after")
    def validate_accounting(self) -> RepositoryContextInputTokenAccounting:
        source = self.source_estimated_inputs
        if self.estimator_identity != source.estimator_identity:
            raise ValueError("token accounting must preserve the estimator identity")
        if self.outcome is not source.outcome:
            raise ValueError("token accounting must preserve the estimated-input outcome")
        if self.estimated_inputs != source.estimated_inputs:
            raise ValueError("token accounting must preserve estimated input order and evidence")
        if self.excluded_candidates != source.excluded_candidates:
            raise ValueError("token accounting must preserve every hard-filter exclusion unchanged")

        expected_total = sum(item.estimated_tokens for item in source.estimated_inputs)
        if self.total_estimated_tokens != expected_total:
            raise ValueError("token accounting total must equal the exact sum of input estimates")

        if expected_total <= self.maximum_context_tokens:
            if (
                self.budget_outcome is not RepositoryContextBudgetOutcomeCode.WITHIN_BUDGET
                or self.remaining_tokens != self.maximum_context_tokens - expected_total
                or self.excess_tokens is not None
            ):
                raise ValueError("within-budget evidence must match total and maximum")
        elif (
            self.budget_outcome is not RepositoryContextBudgetOutcomeCode.EXCEEDS_BUDGET
            or self.remaining_tokens is not None
            or self.excess_tokens != expected_total - self.maximum_context_tokens
        ):
            raise ValueError("exceeds-budget evidence must match total and maximum")
        return self


class RepositoryContextInputBudgetExclusion(BaseModel):
    """One complete estimated input excluded by whole-input prefix selection."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    estimated_input: EstimatedRepositoryContextInput
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    content: str
    input_order: int = Field(gt=0, strict=True)
    estimated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_exclusion(self) -> RepositoryContextInputBudgetExclusion:
        expected = repository_context_input_budget_exclusion(self.estimated_input)
        if self != expected:
            raise ValueError("budget exclusion must preserve its estimated input unchanged")
        return self


class RepositoryContextInputBudgetSelection(BaseModel):
    """Longest whole-input prefix selected from one complete accounting result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_accounting: RepositoryContextInputTokenAccounting
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    outcome: RetrievalTraceOutcomeCode
    estimated_inputs: tuple[EstimatedRepositoryContextInput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()
    maximum_context_tokens: int = Field(gt=0, strict=True)
    total_estimated_tokens: int = Field(ge=0, strict=True)
    budget_outcome: RepositoryContextBudgetOutcomeCode
    excess_tokens: int | None = Field(default=None, gt=0, strict=True)
    admitted_inputs: tuple[EstimatedRepositoryContextInput, ...] = ()
    budget_exclusions: tuple[RepositoryContextInputBudgetExclusion, ...] = ()
    admitted_estimated_tokens: int = Field(ge=0, strict=True)
    excluded_estimated_tokens: int = Field(ge=0, strict=True)
    remaining_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_selection(self) -> RepositoryContextInputBudgetSelection:
        source = self.source_accounting
        if self.estimator_identity != source.estimator_identity:
            raise ValueError("budget selection must preserve the estimator identity")
        if self.outcome is not source.outcome:
            raise ValueError("budget selection must preserve the source outcome")
        if self.estimated_inputs != source.estimated_inputs:
            raise ValueError("budget selection must preserve every estimated input unchanged")
        if self.excluded_candidates != source.excluded_candidates:
            raise ValueError("budget selection must preserve every hard-filter exclusion unchanged")
        if self.maximum_context_tokens != source.maximum_context_tokens:
            raise ValueError("budget selection must preserve the maximum context tokens")
        if self.total_estimated_tokens != source.total_estimated_tokens:
            raise ValueError("budget selection must preserve the total estimated tokens")
        if (
            self.budget_outcome is not source.budget_outcome
            or self.excess_tokens != source.excess_tokens
        ):
            raise ValueError("budget selection must preserve the accounting budget evidence")

        admitted_count = longest_fitting_repository_context_input_prefix_length(source)
        expected_admitted = source.estimated_inputs[:admitted_count]
        expected_exclusions = tuple(
            repository_context_input_budget_exclusion(item)
            for item in source.estimated_inputs[admitted_count:]
        )
        if self.admitted_inputs != expected_admitted:
            raise ValueError("admitted inputs must be the longest whole-input lexical-order prefix")
        if self.budget_exclusions != expected_exclusions:
            raise ValueError(
                "budget exclusions must preserve the complete non-admitted suffix unchanged"
            )

        expected_admitted_total = sum(item.estimated_tokens for item in expected_admitted)
        expected_excluded_total = sum(
            item.estimated_tokens for item in source.estimated_inputs[admitted_count:]
        )
        if self.admitted_estimated_tokens != expected_admitted_total:
            raise ValueError("admitted token total must equal the exact admitted estimate sum")
        if self.excluded_estimated_tokens != expected_excluded_total:
            raise ValueError("excluded token total must equal the exact excluded estimate sum")
        if expected_admitted_total + expected_excluded_total != source.total_estimated_tokens:
            raise ValueError(
                "admitted and excluded token totals must preserve the accounting total"
            )
        if self.remaining_tokens != source.maximum_context_tokens - expected_admitted_total:
            raise ValueError("remaining tokens must equal maximum minus admitted tokens")
        return self


class RepositoryContextTokenEstimationFailure(BaseModel):
    """Deterministic closed failure for one loaded repository input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_loaded_inputs: LoadedRepositoryContextInputs
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    failed_input: LoadedRepositoryContextInput
    input_order: int = Field(gt=0, strict=True)
    failure: RepositoryContextTokenEstimationFailureCode

    @model_validator(mode="after")
    def validate_failed_input(self) -> RepositoryContextTokenEstimationFailure:
        try:
            expected_order = self.source_loaded_inputs.loaded_inputs.index(self.failed_input) + 1
        except ValueError as error:
            raise ValueError(
                "token-estimation failure input must belong to the loaded inputs"
            ) from error
        if self.input_order != expected_order:
            raise ValueError("token-estimation failure order must identify the failed input")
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


def estimated_repository_context_input(
    loaded_input: LoadedRepositoryContextInput,
    estimator_identity: RepositoryContextTokenEstimatorIdentity,
    input_order: int,
    estimated_tokens: int,
) -> EstimatedRepositoryContextInput:
    return EstimatedRepositoryContextInput.model_construct(
        loaded_input=loaded_input,
        estimator_identity=estimator_identity,
        candidate_identity=loaded_input.candidate_identity,
        provenance=loaded_input.provenance,
        lexical_rank=loaded_input.lexical_rank,
        inclusion_reason=loaded_input.inclusion_reason,
        content=loaded_input.content,
        input_order=input_order,
        estimated_tokens=estimated_tokens,
    )


def repository_context_input_budget_exclusion(
    estimated_input: EstimatedRepositoryContextInput,
) -> RepositoryContextInputBudgetExclusion:
    return RepositoryContextInputBudgetExclusion.model_construct(
        estimated_input=estimated_input,
        candidate_identity=estimated_input.candidate_identity,
        provenance=estimated_input.provenance,
        lexical_rank=estimated_input.lexical_rank,
        inclusion_reason=estimated_input.inclusion_reason,
        content=estimated_input.content,
        input_order=estimated_input.input_order,
        estimated_tokens=estimated_input.estimated_tokens,
    )


def longest_fitting_repository_context_input_prefix_length(
    accounting: RepositoryContextInputTokenAccounting,
) -> int:
    admitted_tokens = 0
    for index, item in enumerate(accounting.estimated_inputs):
        if admitted_tokens + item.estimated_tokens > accounting.maximum_context_tokens:
            return index
        admitted_tokens += item.estimated_tokens
    return len(accounting.estimated_inputs)
