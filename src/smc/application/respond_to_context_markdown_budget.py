"""Apply the fail-closed response to one completed Markdown accounting result."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.account_context_markdown_tokens import (
    ContextMarkdownTokenAccountingResult,
)
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_markdown_accounting import (
    ContextMarkdownBudgetOutcomeCode,
    ContextMarkdownTokenAccounting,
    ContextMarkdownTokenEstimationFailure,
)
from smc.domain.context_markdown_budget_response import (
    FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1,
    ContextMarkdownBudgetExceededFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextMarkdownBudgetResponseResult = (
    ContextMarkdownTokenAccounting
    | ContextMarkdownBudgetExceededFailure
    | ContextMarkdownTokenEstimationFailure
    | RepositoryCandidateRetrievalFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryContextTokenEstimationFailure
)


class RespondToContextMarkdownBudgetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    accounting_result: ContextMarkdownTokenAccountingResult


class FailClosedContextMarkdownBudgetResponder:
    """Admit within-budget evidence or terminate with exact over-budget evidence."""

    def respond(
        self,
        request: RespondToContextMarkdownBudgetRequest,
    ) -> ContextMarkdownBudgetResponseResult:
        source = request.accounting_result

        if isinstance(
            source,
            RepositoryCandidateRetrievalFailure
            | RepositoryContextInputLoadingFailure
            | RepositoryContextTokenEstimationFailure,
        ):
            return source
        if isinstance(source, ContextMarkdownTokenEstimationFailure):
            return source
        if source.budget_outcome is ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET:
            return source
        return ContextMarkdownBudgetExceededFailure(
            response_identity=FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1,
            source_accounting=source,
        )
