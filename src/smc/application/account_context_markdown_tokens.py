"""Account for the exact complete rendered Markdown context once."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.ports.context_markdown_token_estimator import (
    ContextMarkdownTokenEstimate,
    ContextMarkdownTokenEstimateRequest,
    ContextMarkdownTokenEstimatorPort,
)
from smc.application.render_context_markdown import ContextMarkdownRenderingResult
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_markdown import RenderedContextMarkdown
from smc.domain.context_markdown_accounting import (
    CANONICAL_CONTEXT_MARKDOWN_ACCOUNTING_V1,
    ContextMarkdownBudgetOutcomeCode,
    ContextMarkdownTokenAccounting,
    ContextMarkdownTokenEstimationFailure,
    ContextMarkdownTokenEstimationFailureCode,
    ContextMarkdownTokenEstimatorIdentity,
    context_markdown_maximum_context_tokens,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextMarkdownTokenAccountingResult = (
    ContextMarkdownTokenAccounting
    | ContextMarkdownTokenEstimationFailure
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class AccountContextMarkdownTokensRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rendering_result: ContextMarkdownRenderingResult


class DeterministicContextMarkdownTokenAccountant:
    """Validate one estimator response and derive exact Markdown budget fit."""

    def __init__(self, estimator: ContextMarkdownTokenEstimatorPort) -> None:
        self._estimator = estimator

    def account(
        self,
        request: AccountContextMarkdownTokensRequest,
    ) -> ContextMarkdownTokenAccountingResult:
        source = request.rendering_result
        if not isinstance(source, RenderedContextMarkdown):
            return source

        estimator_identity = self._estimator.identity
        estimate = self._estimator.estimate(
            ContextMarkdownTokenEstimateRequest(source_rendered_context=source)
        )
        failure = _validate_estimate(
            estimate,
            estimator_identity=estimator_identity,
            source=source,
        )
        if failure is not None:
            return ContextMarkdownTokenEstimationFailure(
                source_rendered_context=source,
                estimator_identity=estimator_identity,
                failure=failure,
            )

        assert estimate.estimated_tokens is not None
        maximum = context_markdown_maximum_context_tokens(source)
        if estimate.estimated_tokens <= maximum:
            outcome = ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET
            remaining_tokens = maximum - estimate.estimated_tokens
            excess_tokens = None
        else:
            outcome = ContextMarkdownBudgetOutcomeCode.EXCEEDS_BUDGET
            remaining_tokens = None
            excess_tokens = estimate.estimated_tokens - maximum

        return ContextMarkdownTokenAccounting(
            source_rendered_context=source,
            accounting_identity=CANONICAL_CONTEXT_MARKDOWN_ACCOUNTING_V1,
            estimator_identity=estimator_identity,
            maximum_context_tokens=maximum,
            estimated_tokens=estimate.estimated_tokens,
            budget_outcome=outcome,
            remaining_tokens=remaining_tokens,
            excess_tokens=excess_tokens,
        )


def _validate_estimate(
    estimate: ContextMarkdownTokenEstimate,
    *,
    estimator_identity: ContextMarkdownTokenEstimatorIdentity,
    source: RenderedContextMarkdown,
) -> ContextMarkdownTokenEstimationFailureCode | None:
    if estimate.estimator_identity != estimator_identity:
        return ContextMarkdownTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY
    if estimate.source_rendered_context is not source:
        return ContextMarkdownTokenEstimationFailureCode.INCONSISTENT_RENDERED_CONTEXT_EVIDENCE
    if estimate.estimated_tokens is None:
        return ContextMarkdownTokenEstimationFailureCode.MISSING_ESTIMATE
    if isinstance(estimate.estimated_tokens, bool) or not isinstance(
        estimate.estimated_tokens, int
    ):
        return ContextMarkdownTokenEstimationFailureCode.INVALID_ESTIMATE
    if estimate.estimated_tokens < 0:
        return ContextMarkdownTokenEstimationFailureCode.NEGATIVE_ESTIMATE
    return None
