"""Hand the canonical repository-evidence capacity to whole-input selection."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.account_repository_context_input_tokens import (
    AccountRepositoryContextInputTokensRequest,
    DeterministicRepositoryContextInputTokenAccountant,
)
from smc.application.estimate_repository_context_input_tokens import (
    RepositoryContextTokenEstimationResult,
)
from smc.application.select_repository_context_inputs import (
    DeterministicRepositoryContextInputSelector,
    SelectRepositoryContextInputsRequest,
)
from smc.domain.context_budget import ContextSectionBudgetAllocation
from smc.domain.repository_evidence import (
    RepositoryEvidenceSectionBudgetHandoff,
    repository_evidence_section_budget,
)


class HandoffRepositoryEvidenceSectionBudgetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    section_budget_allocation: ContextSectionBudgetAllocation
    estimated_inputs: RepositoryContextTokenEstimationResult


class DeterministicRepositoryEvidenceSectionBudgetHandoff:
    """Apply only the allocated repository-evidence capacity to existing policy."""

    def handoff(
        self,
        request: HandoffRepositoryEvidenceSectionBudgetRequest,
    ) -> RepositoryEvidenceSectionBudgetHandoff:
        allocation = request.section_budget_allocation
        repository_budget = repository_evidence_section_budget(allocation)
        accounting = DeterministicRepositoryContextInputTokenAccountant().account(
            AccountRepositoryContextInputTokensRequest(
                estimated_inputs=request.estimated_inputs,
                maximum_context_tokens=repository_budget.allocated_tokens,
            )
        )
        result = DeterministicRepositoryContextInputSelector().select(
            SelectRepositoryContextInputsRequest(accounting=accounting)
        )
        return RepositoryEvidenceSectionBudgetHandoff(
            source_section_budget_allocation=allocation,
            repository_evidence_budget=repository_budget,
            maximum_tokens=allocation.maximum_tokens,
            maximum_context_tokens=allocation.maximum_context_tokens,
            repository_evidence_capacity_tokens=repository_budget.allocated_tokens,
            repository_context_input_result=result,
        )
