"""Apply the fail-closed response to one completed JSON accounting result."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.account_context_json_tokens import ContextJsonTokenAccountingResult
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_json_accounting import (
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimationFailure,
)
from smc.domain.context_json_budget_response import (
    FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1,
    ContextJsonBudgetExceededFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextJsonBudgetResponseResult = (
    ContextJsonTokenAccounting
    | ContextJsonBudgetExceededFailure
    | ContextJsonTokenEstimationFailure
    | RepositoryCandidateRetrievalFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryContextTokenEstimationFailure
)


class RespondToContextJsonBudgetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    accounting_result: ContextJsonTokenAccountingResult


class FailClosedContextJsonBudgetResponder:
    """Admit within-budget evidence or terminate with exact over-budget evidence."""

    def respond(
        self,
        request: RespondToContextJsonBudgetRequest,
    ) -> ContextJsonBudgetResponseResult:
        source = request.accounting_result

        if isinstance(
            source,
            RepositoryCandidateRetrievalFailure
            | RepositoryContextInputLoadingFailure
            | RepositoryContextTokenEstimationFailure,
        ):
            return source
        if isinstance(source, ContextJsonTokenEstimationFailure):
            return source
        if source.budget_outcome is ContextJsonBudgetOutcomeCode.WITHIN_BUDGET:
            return source
        return ContextJsonBudgetExceededFailure(
            response_identity=FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1,
            source_accounting=source,
        )
