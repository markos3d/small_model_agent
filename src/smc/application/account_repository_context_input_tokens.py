"""Deterministic total token accounting over successful estimated repository inputs."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.estimate_repository_context_input_tokens import (
    RepositoryContextTokenEstimationResult,
)
from smc.domain.context_input import (
    EstimatedRepositoryContextInputs,
    RepositoryContextBudgetOutcomeCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputTokenAccounting,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryContextInputTokenAccountingResult = (
    RepositoryContextInputTokenAccounting
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class AccountRepositoryContextInputTokensRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    estimated_inputs: RepositoryContextTokenEstimationResult
    maximum_context_tokens: int = Field(gt=0, strict=True)


class DeterministicRepositoryContextInputTokenAccountant:
    """Sum unchanged estimates and report their exact deterministic budget fit."""

    def account(
        self,
        request: AccountRepositoryContextInputTokensRequest,
    ) -> RepositoryContextInputTokenAccountingResult:
        if isinstance(
            request.estimated_inputs,
            RepositoryContextTokenEstimationFailure
            | RepositoryContextInputLoadingFailure
            | RepositoryCandidateRetrievalFailure,
        ):
            return request.estimated_inputs

        return self._account_estimated_inputs(
            request.estimated_inputs,
            request.maximum_context_tokens,
        )

    @staticmethod
    def _account_estimated_inputs(
        estimated_inputs: EstimatedRepositoryContextInputs,
        maximum_context_tokens: int,
    ) -> RepositoryContextInputTokenAccounting:
        total = sum(item.estimated_tokens for item in estimated_inputs.estimated_inputs)
        if total <= maximum_context_tokens:
            budget_outcome = RepositoryContextBudgetOutcomeCode.WITHIN_BUDGET
            remaining_tokens = maximum_context_tokens - total
            excess_tokens = None
        else:
            budget_outcome = RepositoryContextBudgetOutcomeCode.EXCEEDS_BUDGET
            remaining_tokens = None
            excess_tokens = total - maximum_context_tokens

        return RepositoryContextInputTokenAccounting(
            source_estimated_inputs=estimated_inputs,
            estimator_identity=estimated_inputs.estimator_identity,
            outcome=estimated_inputs.outcome,
            estimated_inputs=estimated_inputs.estimated_inputs,
            excluded_candidates=estimated_inputs.excluded_candidates,
            maximum_context_tokens=maximum_context_tokens,
            total_estimated_tokens=total,
            budget_outcome=budget_outcome,
            remaining_tokens=remaining_tokens,
            excess_tokens=excess_tokens,
        )
