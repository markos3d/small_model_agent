"""Account for the exact complete rendered JSON context once."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.ports.context_json_token_estimator import (
    ContextJsonTokenEstimate,
    ContextJsonTokenEstimateRequest,
    ContextJsonTokenEstimatorPort,
)
from smc.application.render_context_json import ContextJsonRenderingResult
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_json import RenderedContextJson
from smc.domain.context_json_accounting import (
    CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimationFailure,
    ContextJsonTokenEstimationFailureCode,
    ContextJsonTokenEstimatorIdentity,
    context_json_maximum_context_tokens,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextJsonTokenAccountingResult = (
    ContextJsonTokenAccounting
    | ContextJsonTokenEstimationFailure
    | RepositoryCandidateRetrievalFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryContextTokenEstimationFailure
)


class AccountContextJsonTokensRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rendering_result: ContextJsonRenderingResult


class DeterministicContextJsonTokenAccountant:
    """Validate one estimator response and derive exact JSON budget fit."""

    def __init__(self, estimator: ContextJsonTokenEstimatorPort) -> None:
        self._estimator = estimator

    def account(
        self,
        request: AccountContextJsonTokensRequest,
    ) -> ContextJsonTokenAccountingResult:
        source = request.rendering_result
        if isinstance(source, RepositoryCandidateRetrievalFailure):
            return source
        if isinstance(source, RepositoryContextInputLoadingFailure):
            return source
        if isinstance(source, RepositoryContextTokenEstimationFailure):
            return source

        estimator_identity = self._estimator.identity
        estimate = self._estimator.estimate(
            ContextJsonTokenEstimateRequest(source_rendered_context=source)
        )
        failure = _validate_estimate(
            estimate,
            estimator_identity=estimator_identity,
            source=source,
        )
        if failure is not None:
            return ContextJsonTokenEstimationFailure(
                source_rendered_context=source,
                estimator_identity=estimator_identity,
                failure=failure,
            )

        assert estimate.estimated_tokens is not None
        maximum = context_json_maximum_context_tokens(source)
        if estimate.estimated_tokens <= maximum:
            outcome = ContextJsonBudgetOutcomeCode.WITHIN_BUDGET
            remaining_tokens = maximum - estimate.estimated_tokens
            excess_tokens = None
        else:
            outcome = ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET
            remaining_tokens = None
            excess_tokens = estimate.estimated_tokens - maximum

        return ContextJsonTokenAccounting(
            source_rendered_context=source,
            accounting_identity=CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
            estimator_identity=estimator_identity,
            maximum_context_tokens=maximum,
            estimated_tokens=estimate.estimated_tokens,
            budget_outcome=outcome,
            remaining_tokens=remaining_tokens,
            excess_tokens=excess_tokens,
        )


def _validate_estimate(
    estimate: ContextJsonTokenEstimate,
    *,
    estimator_identity: ContextJsonTokenEstimatorIdentity,
    source: RenderedContextJson,
) -> ContextJsonTokenEstimationFailureCode | None:
    if estimate.estimator_identity != estimator_identity:
        return ContextJsonTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY
    if estimate.source_rendered_context is not source:
        return ContextJsonTokenEstimationFailureCode.INCONSISTENT_RENDERED_CONTEXT_EVIDENCE
    if estimate.estimated_tokens is None:
        return ContextJsonTokenEstimationFailureCode.MISSING_ESTIMATE
    if isinstance(estimate.estimated_tokens, bool) or not isinstance(
        estimate.estimated_tokens, int
    ):
        return ContextJsonTokenEstimationFailureCode.INVALID_ESTIMATE
    if estimate.estimated_tokens < 0:
        return ContextJsonTokenEstimationFailureCode.NEGATIVE_ESTIMATE
    return None
