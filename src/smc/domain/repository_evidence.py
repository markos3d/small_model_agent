from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import (
    ContextSectionBudget,
    ContextSectionBudgetAllocation,
    ContextSectionIdentity,
)
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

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


def repository_evidence_section_budget(
    allocation: ContextSectionBudgetAllocation,
) -> ContextSectionBudget:
    """Return the canonical repository-evidence allocation."""

    return next(
        budget
        for budget in allocation.section_budgets
        if budget.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
    )
