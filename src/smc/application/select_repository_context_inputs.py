"""Deterministic whole-input budget selection over repository token accounting."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.account_repository_context_input_tokens import (
    RepositoryContextInputTokenAccountingResult,
)
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputTokenAccounting,
    RepositoryContextTokenEstimationFailure,
    longest_fitting_repository_context_input_prefix_length,
    repository_context_input_budget_exclusion,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryContextInputSelectionResult = (
    RepositoryContextInputBudgetSelection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SelectRepositoryContextInputsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    accounting: RepositoryContextInputTokenAccountingResult


class DeterministicRepositoryContextInputSelector:
    """Admit the longest unchanged lexical-order prefix that fits the maximum."""

    def select(
        self,
        request: SelectRepositoryContextInputsRequest,
    ) -> RepositoryContextInputSelectionResult:
        if isinstance(
            request.accounting,
            RepositoryContextTokenEstimationFailure
            | RepositoryContextInputLoadingFailure
            | RepositoryCandidateRetrievalFailure,
        ):
            return request.accounting

        return self._select_accounted_inputs(request.accounting)

    @staticmethod
    def _select_accounted_inputs(
        accounting: RepositoryContextInputTokenAccounting,
    ) -> RepositoryContextInputBudgetSelection:
        admitted_count = longest_fitting_repository_context_input_prefix_length(accounting)
        admitted_inputs = accounting.estimated_inputs[:admitted_count]
        excluded_inputs = accounting.estimated_inputs[admitted_count:]
        admitted_total = sum(item.estimated_tokens for item in admitted_inputs)
        excluded_total = sum(item.estimated_tokens for item in excluded_inputs)

        return RepositoryContextInputBudgetSelection(
            source_accounting=accounting,
            estimator_identity=accounting.estimator_identity,
            outcome=accounting.outcome,
            estimated_inputs=accounting.estimated_inputs,
            excluded_candidates=accounting.excluded_candidates,
            maximum_context_tokens=accounting.maximum_context_tokens,
            total_estimated_tokens=accounting.total_estimated_tokens,
            budget_outcome=accounting.budget_outcome,
            excess_tokens=accounting.excess_tokens,
            admitted_inputs=admitted_inputs,
            budget_exclusions=tuple(
                repository_context_input_budget_exclusion(item) for item in excluded_inputs
            ),
            admitted_estimated_tokens=admitted_total,
            excluded_estimated_tokens=excluded_total,
            remaining_tokens=accounting.maximum_context_tokens - admitted_total,
        )
