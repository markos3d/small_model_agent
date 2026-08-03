from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.account_context_markdown_tokens import (
    AccountContextMarkdownTokensRequest,
    DeterministicContextMarkdownTokenAccountant,
)
from smc.application.ports.context_markdown_token_estimator import (
    ContextMarkdownTokenEstimate,
    ContextMarkdownTokenEstimateRequest,
)
from smc.domain.context_markdown import RenderedContextMarkdown
from smc.domain.context_markdown_accounting import (
    CANONICAL_CONTEXT_MARKDOWN_ACCOUNTING_V1,
    ContextMarkdownAccountingIdentity,
    ContextMarkdownBudgetOutcomeCode,
    ContextMarkdownTokenAccounting,
    ContextMarkdownTokenEstimationFailure,
    ContextMarkdownTokenEstimationFailureCode,
    ContextMarkdownTokenEstimatorIdentity,
)
from tests.unit.test_render_context_markdown import _aggregate, _render, _upstream_failures

TEST_ESTIMATOR_IDENTITY = ContextMarkdownTokenEstimatorIdentity(
    name="exact_test_markdown_estimator",
    version=1,
)


class TestMarkdownEstimator:
    __test__ = False

    def __init__(
        self,
        estimated_tokens: object,
        *,
        response_identity: ContextMarkdownTokenEstimatorIdentity = TEST_ESTIMATOR_IDENTITY,
        response_source: RenderedContextMarkdown | None = None,
    ) -> None:
        self._estimated_tokens = estimated_tokens
        self._response_identity = response_identity
        self._response_source = response_source
        self.identity_accesses = 0
        self.requests: list[ContextMarkdownTokenEstimateRequest] = []

    @property
    def identity(self) -> ContextMarkdownTokenEstimatorIdentity:
        self.identity_accesses += 1
        return TEST_ESTIMATOR_IDENTITY

    def estimate(
        self,
        request: ContextMarkdownTokenEstimateRequest,
    ) -> ContextMarkdownTokenEstimate:
        self.requests.append(request)
        return ContextMarkdownTokenEstimate(
            estimator_identity=self._response_identity,
            source_rendered_context=self._response_source or request.source_rendered_context,
            estimated_tokens=self._estimated_tokens,  # type: ignore[arg-type]
        )


def _account(
    rendered: RenderedContextMarkdown,
    estimator: TestMarkdownEstimator,
) -> ContextMarkdownTokenAccounting | ContextMarkdownTokenEstimationFailure:
    result = DeterministicContextMarkdownTokenAccountant(estimator).account(
        AccountContextMarkdownTokensRequest(rendering_result=rendered)
    )
    assert isinstance(
        result,
        ContextMarkdownTokenAccounting | ContextMarkdownTokenEstimationFailure,
    )
    return result


@pytest.mark.parametrize(
    ("estimate", "outcome", "remaining", "excess"),
    (
        (60, ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET, 40, None),
        (100, ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET, 0, None),
        (101, ContextMarkdownBudgetOutcomeCode.EXCEEDS_BUDGET, None, 1),
    ),
)
def test_accountant_reports_closed_budget_outcomes_without_changing_rendering(
    estimate: int,
    outcome: ContextMarkdownBudgetOutcomeCode,
    remaining: int | None,
    excess: int | None,
) -> None:
    rendered = _render(_aggregate(maximum_context_tokens=100))
    original_text = rendered.text
    estimator = TestMarkdownEstimator(estimate)

    result = _account(rendered, estimator)

    assert isinstance(result, ContextMarkdownTokenAccounting)
    assert result.source_rendered_context is rendered
    assert result.source_rendered_context.source_context_sections is (
        rendered.source_context_sections
    )
    assert result.source_rendered_context.text is original_text
    assert result.accounting_identity is CANONICAL_CONTEXT_MARKDOWN_ACCOUNTING_V1
    assert result.estimator_identity is TEST_ESTIMATOR_IDENTITY
    assert result.maximum_context_tokens == 100
    assert result.estimated_tokens == estimate
    assert result.budget_outcome is outcome
    assert result.remaining_tokens == remaining
    assert result.excess_tokens == excess
    assert estimator.identity_accesses == 1
    assert len(estimator.requests) == 1
    assert estimator.requests[0].source_rendered_context is rendered


def test_accountant_derives_maximum_from_preserved_aggregate_allocation() -> None:
    rendered = _render(_aggregate(maximum_context_tokens=137))
    estimator = TestMarkdownEstimator(130)

    result = _account(rendered, estimator)

    assert isinstance(result, ContextMarkdownTokenAccounting)
    assert result.maximum_context_tokens == 137
    assert result.remaining_tokens == 7
    assert set(AccountContextMarkdownTokensRequest.model_fields) == {"rendering_result"}


@pytest.mark.parametrize("failure", _upstream_failures())
def test_accountant_passes_upstream_failures_without_estimator_access(failure: object) -> None:
    class FailingOnAccessEstimator:
        @property
        def identity(self) -> ContextMarkdownTokenEstimatorIdentity:
            raise AssertionError("upstream failure must not read estimator identity")

        def estimate(
            self,
            request: ContextMarkdownTokenEstimateRequest,
        ) -> ContextMarkdownTokenEstimate:
            raise AssertionError("upstream failure must not invoke estimator")

    result = DeterministicContextMarkdownTokenAccountant(FailingOnAccessEstimator()).account(
        AccountContextMarkdownTokensRequest(rendering_result=failure)  # type: ignore[arg-type]
    )

    assert result is failure


@pytest.mark.parametrize(
    ("response_identity", "source_kind", "estimate", "expected"),
    (
        (
            ContextMarkdownTokenEstimatorIdentity(name="other_estimator", version=1),
            "disconnected",
            None,
            ContextMarkdownTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "disconnected",
            None,
            ContextMarkdownTokenEstimationFailureCode.INCONSISTENT_RENDERED_CONTEXT_EVIDENCE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            None,
            ContextMarkdownTokenEstimationFailureCode.MISSING_ESTIMATE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            True,
            ContextMarkdownTokenEstimationFailureCode.INVALID_ESTIMATE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            1.5,
            ContextMarkdownTokenEstimationFailureCode.INVALID_ESTIMATE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            -1,
            ContextMarkdownTokenEstimationFailureCode.NEGATIVE_ESTIMATE,
        ),
    ),
)
def test_accountant_returns_first_estimator_evidence_failure_in_defined_order(
    response_identity: ContextMarkdownTokenEstimatorIdentity,
    source_kind: str,
    estimate: object,
    expected: ContextMarkdownTokenEstimationFailureCode,
) -> None:
    rendered = _render(_aggregate())
    response_source = rendered if source_kind == "exact" else rendered.model_copy(deep=True)
    estimator = TestMarkdownEstimator(
        estimate,
        response_identity=response_identity,
        response_source=response_source,
    )

    result = _account(rendered, estimator)

    assert isinstance(result, ContextMarkdownTokenEstimationFailure)
    assert result.source_rendered_context is rendered
    assert result.estimator_identity is TEST_ESTIMATOR_IDENTITY
    assert result.failure is expected
    assert estimator.identity_accesses == 1
    assert len(estimator.requests) == 1


def test_contracts_are_closed_immutable_strict_and_versioned() -> None:
    rendered = _render(_aggregate())
    request = AccountContextMarkdownTokensRequest(rendering_result=rendered)
    estimate_request = ContextMarkdownTokenEstimateRequest(source_rendered_context=rendered)
    estimate = ContextMarkdownTokenEstimate(
        estimator_identity=TEST_ESTIMATOR_IDENTITY,
        source_rendered_context=rendered,
        estimated_tokens=10,
    )
    failure = ContextMarkdownTokenEstimationFailure(
        source_rendered_context=rendered,
        estimator_identity=TEST_ESTIMATOR_IDENTITY,
        failure=ContextMarkdownTokenEstimationFailureCode.MISSING_ESTIMATE,
    )
    result = _account(rendered, TestMarkdownEstimator(10))
    assert isinstance(result, ContextMarkdownTokenAccounting)

    assert tuple(ContextMarkdownTokenEstimationFailureCode) == (
        ContextMarkdownTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY,
        ContextMarkdownTokenEstimationFailureCode.INCONSISTENT_RENDERED_CONTEXT_EVIDENCE,
        ContextMarkdownTokenEstimationFailureCode.MISSING_ESTIMATE,
        ContextMarkdownTokenEstimationFailureCode.INVALID_ESTIMATE,
        ContextMarkdownTokenEstimationFailureCode.NEGATIVE_ESTIMATE,
    )
    assert tuple(ContextMarkdownBudgetOutcomeCode) == (
        ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET,
        ContextMarkdownBudgetOutcomeCode.EXCEEDS_BUDGET,
    )

    with pytest.raises(ValidationError):
        ContextMarkdownAccountingIdentity(name="Canonical", version=1)
    with pytest.raises(ValidationError):
        ContextMarkdownTokenEstimatorIdentity(name="test", version=0)
    with pytest.raises(ValidationError):
        AccountContextMarkdownTokensRequest.model_validate(
            {"rendering_result": rendered, "maximum_context_tokens": 100}
        )
    with pytest.raises(ValidationError):
        ContextMarkdownTokenEstimationFailure.model_validate(
            {
                "source_rendered_context": failure.source_rendered_context,
                "estimator_identity": failure.estimator_identity,
                "failure": failure.failure,
                "unknown": "rejected",
            }
        )
    with pytest.raises(ValidationError):
        ContextMarkdownTokenAccounting.model_validate(
            {
                "source_rendered_context": result.source_rendered_context,
                "accounting_identity": result.accounting_identity,
                "estimator_identity": result.estimator_identity,
                "maximum_context_tokens": result.maximum_context_tokens,
                "estimated_tokens": result.estimated_tokens,
                "budget_outcome": result.budget_outcome,
                "remaining_tokens": result.remaining_tokens,
                "excess_tokens": result.excess_tokens,
                "unknown": "rejected",
            }
        )
    with pytest.raises(ValidationError):
        ContextMarkdownTokenAccounting.model_validate(
            {
                "source_rendered_context": result.source_rendered_context,
                "accounting_identity": result.accounting_identity,
                "estimator_identity": result.estimator_identity,
                "maximum_context_tokens": result.maximum_context_tokens,
                "estimated_tokens": True,
                "budget_outcome": result.budget_outcome,
                "remaining_tokens": result.remaining_tokens,
                "excess_tokens": result.excess_tokens,
            }
        )
    with pytest.raises(ValidationError):
        request.rendering_result = rendered
    with pytest.raises(ValidationError):
        failure.failure = ContextMarkdownTokenEstimationFailureCode.INVALID_ESTIMATE
    with pytest.raises(ValidationError):
        result.remaining_tokens = 90
    with pytest.raises(ValidationError):
        TEST_ESTIMATOR_IDENTITY.version = 2
    with pytest.raises(FrozenInstanceError):
        estimate_request.source_rendered_context = rendered
    with pytest.raises(FrozenInstanceError):
        estimate.estimated_tokens = 11
    with pytest.raises(TypeError):
        ContextMarkdownTokenEstimateRequest(  # type: ignore[call-arg]
            source_rendered_context=rendered,
            unknown="rejected",
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    (
        (
            {
                "accounting_identity": {
                    "name": "canonical_context_markdown_accounting",
                    "version": 2,
                }
            },
            "supported identity",
        ),
        ({"maximum_context_tokens": 99}, "preserve the rendered aggregate allocation"),
        ({"remaining_tokens": 91}, "within-budget evidence"),
        (
            {
                "budget_outcome": "exceeds_budget",
                "remaining_tokens": None,
                "excess_tokens": 1,
            },
            "within-budget evidence",
        ),
    ),
)
def test_accounting_rejects_disconnected_or_inconsistent_evidence(
    changes: dict[str, Any],
    message: str,
) -> None:
    rendered = _render(_aggregate(maximum_context_tokens=100))
    valid = {
        "source_rendered_context": rendered,
        "accounting_identity": CANONICAL_CONTEXT_MARKDOWN_ACCOUNTING_V1,
        "estimator_identity": TEST_ESTIMATOR_IDENTITY,
        "maximum_context_tokens": 100,
        "estimated_tokens": 10,
        "budget_outcome": ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET,
        "remaining_tokens": 90,
        "excess_tokens": None,
    }

    with pytest.raises(ValidationError, match=message):
        ContextMarkdownTokenAccounting.model_validate({**valid, **changes})
