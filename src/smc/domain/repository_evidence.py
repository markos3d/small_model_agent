from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import (
    ContextSectionBudget,
    ContextSectionBudgetAllocation,
    ContextSectionIdentity,
)
from smc.domain.context_input import (
    EstimatedRepositoryContextInput,
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.retrieval_candidate import (
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
    RetrievalExplanationReasonCode,
)

type RepositoryEvidenceContextInputResult = (
    RepositoryContextInputBudgetSelection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class RepositoryEvidenceSectionBudgetHandoff(BaseModel):
    """Section capacity handed to one unchanged repository context-input result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_section_budget_allocation: ContextSectionBudgetAllocation
    repository_evidence_budget: ContextSectionBudget
    maximum_tokens: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    repository_evidence_capacity_tokens: int = Field(gt=0, strict=True)
    repository_context_input_result: RepositoryEvidenceContextInputResult

    @model_validator(mode="after")
    def validate_handoff(self) -> RepositoryEvidenceSectionBudgetHandoff:
        allocation = self.source_section_budget_allocation
        expected_budget = next(
            budget
            for budget in allocation.section_budgets
            if budget.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
        )
        if self.repository_evidence_budget != expected_budget:
            raise ValueError(
                "repository-evidence handoff must preserve its canonical section budget"
            )
        if self.maximum_tokens != allocation.maximum_tokens:
            raise ValueError("handoff maximum tokens must preserve the full model window")
        if self.maximum_context_tokens != allocation.maximum_context_tokens:
            raise ValueError(
                "handoff maximum context tokens must preserve the derived context maximum"
            )
        if self.repository_evidence_capacity_tokens != expected_budget.allocated_tokens:
            raise ValueError(
                "repository-evidence capacity must equal the canonical section allocation"
            )

        result = self.repository_context_input_result
        if (
            isinstance(result, RepositoryContextInputBudgetSelection)
            and result.maximum_context_tokens != self.repository_evidence_capacity_tokens
        ):
            raise ValueError(
                "repository context-input selection maximum must equal repository-evidence capacity"
            )
        return self


class RepositoryEvidenceRepresentationKind(StrEnum):
    """Closed representation kinds supported by deterministic planning."""

    FULL_FILE = "full_file"


class RepositoryEvidenceRepresentationPlannerIdentity(BaseModel):
    """Stable name and version of one repository-evidence planning contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1 = RepositoryEvidenceRepresentationPlannerIdentity(
    name="admitted_full_file",
    version=1,
)


class PlannedRepositoryEvidenceRepresentation(BaseModel):
    """Full-file metadata for one unchanged admitted repository input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_admitted_input: EstimatedRepositoryContextInput
    representation_kind: RepositoryEvidenceRepresentationKind
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    content: str
    input_order: int = Field(gt=0, strict=True)
    representation_order: int = Field(gt=0, strict=True)
    estimated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_representation(self) -> PlannedRepositoryEvidenceRepresentation:
        expected = planned_full_file_repository_evidence_representation(
            self.source_admitted_input,
            self.representation_order,
        )
        if self != expected:
            raise ValueError("full-file representation must preserve its admitted input unchanged")
        return self


class RepositoryEvidenceRepresentationPlan(BaseModel):
    """Exact full-file plan over the admitted prefix in one complete handoff."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_handoff: RepositoryEvidenceSectionBudgetHandoff
    planner_identity: RepositoryEvidenceRepresentationPlannerIdentity
    maximum_tokens: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    repository_evidence_capacity_tokens: int = Field(gt=0, strict=True)
    planned_representations: tuple[PlannedRepositoryEvidenceRepresentation, ...] = ()
    planned_representation_tokens: int = Field(ge=0, strict=True)
    remaining_repository_evidence_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_plan(self) -> RepositoryEvidenceRepresentationPlan:
        if self.planner_identity != ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1:
            raise ValueError("representation plan requires the supported planner identity")

        handoff = self.source_handoff
        if self.maximum_tokens != handoff.maximum_tokens:
            raise ValueError("representation plan must preserve the full model window")
        if self.maximum_context_tokens != handoff.maximum_context_tokens:
            raise ValueError("representation plan must preserve the total context maximum")
        if self.repository_evidence_capacity_tokens != handoff.repository_evidence_capacity_tokens:
            raise ValueError("representation plan must preserve repository-evidence capacity")

        selection = handoff.repository_context_input_result
        if not isinstance(selection, RepositoryContextInputBudgetSelection):
            raise ValueError("representation planning requires a successful budget selection")
        expected_representations = tuple(
            planned_full_file_repository_evidence_representation(item, order)
            for order, item in enumerate(selection.admitted_inputs, start=1)
        )
        if self.planned_representations != expected_representations:
            raise ValueError("representations must preserve every admitted input in lexical order")

        expected_total = sum(item.estimated_tokens for item in expected_representations)
        if self.planned_representation_tokens != expected_total:
            raise ValueError(
                "planned representation tokens must equal the exact representation estimate sum"
            )
        if expected_total != selection.admitted_estimated_tokens:
            raise ValueError(
                "planned representation tokens must preserve admitted token accounting"
            )
        if (
            self.remaining_repository_evidence_tokens
            != self.repository_evidence_capacity_tokens - expected_total
        ):
            raise ValueError(
                "remaining repository-evidence tokens must equal capacity minus planned tokens"
            )
        if self.remaining_repository_evidence_tokens != selection.remaining_tokens:
            raise ValueError(
                "representation plan must preserve remaining repository-selection capacity"
            )
        return self


def repository_evidence_section_budget(
    allocation: ContextSectionBudgetAllocation,
) -> ContextSectionBudget:
    """Return the canonical repository-evidence allocation."""

    return next(
        budget
        for budget in allocation.section_budgets
        if budget.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
    )


def planned_full_file_repository_evidence_representation(
    admitted_input: EstimatedRepositoryContextInput,
    representation_order: int,
) -> PlannedRepositoryEvidenceRepresentation:
    """Project one admitted input into unchanged full-file representation metadata."""

    return PlannedRepositoryEvidenceRepresentation.model_construct(
        source_admitted_input=admitted_input,
        representation_kind=RepositoryEvidenceRepresentationKind.FULL_FILE,
        candidate_identity=admitted_input.candidate_identity,
        provenance=admitted_input.provenance,
        lexical_rank=admitted_input.lexical_rank,
        inclusion_reason=admitted_input.inclusion_reason,
        content=admitted_input.content,
        input_order=admitted_input.input_order,
        representation_order=representation_order,
        estimated_tokens=admitted_input.estimated_tokens,
    )
