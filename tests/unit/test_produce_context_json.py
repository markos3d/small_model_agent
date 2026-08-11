from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.ports.context_json_token_estimator import (
    ContextJsonTokenEstimate,
    ContextJsonTokenEstimateRequest,
)
from smc.application.produce_context_json import (
    DeterministicContextJsonProductionCoordinator,
    ProduceContextJsonRequest,
)
from smc.domain.context_json_accounting import (
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimationFailure,
    ContextJsonTokenEstimationFailureCode,
    ContextJsonTokenEstimatorIdentity,
)
from smc.domain.context_json_budget_response import ContextJsonBudgetExceededFailure
from tests.unit.test_account_context_json_tokens import (
    TEST_ESTIMATOR_IDENTITY,
    TestJsonEstimator,
)
from tests.unit.test_render_context_json import _upstream_failures
from tests.unit.test_render_context_markdown import _aggregate


def _produce(source: object, estimator: object) -> object:
    return DeterministicContextJsonProductionCoordinator(estimator).produce(  # type: ignore[arg-type]
        ProduceContextJsonRequest.model_construct(context_sections_result=source)
    )


@pytest.mark.parametrize("estimated_tokens", (99, 100))
def test_production_preserves_exact_json_evidence_when_within_budget(
    estimated_tokens: int,
) -> None:
    aggregate = _aggregate(maximum_context_tokens=100)
    estimator = TestJsonEstimator(estimated_tokens)

    result = _produce(aggregate, estimator)

    assert isinstance(result, ContextJsonTokenAccounting)
    rendered = result.source_rendered_context
    assert rendered.source_context_sections is aggregate
    assert estimator.identity_accesses == 1
    assert len(estimator.requests) == 1
    assert estimator.requests[0].source_rendered_context is rendered
    assert estimator.estimated_texts == [rendered.text]
    assert rendered.text.startswith('{"task":')
    assert rendered.text.endswith("\n")


def test_production_terminates_over_budget_with_the_exact_json_evidence_chain() -> None:
    aggregate = _aggregate(maximum_context_tokens=100)
    estimator = TestJsonEstimator(101)

    result = _produce(aggregate, estimator)

    assert isinstance(result, ContextJsonBudgetExceededFailure)
    accounting = result.source_accounting
    assert accounting.source_rendered_context.source_context_sections is aggregate
    assert estimator.requests[0].source_rendered_context is accounting.source_rendered_context
    assert len(estimator.requests) == 1


@pytest.mark.parametrize("failure", _upstream_failures())
def test_production_preserves_upstream_failures_without_json_estimator_access(
    failure: object,
) -> None:
    class FailingOnAccessEstimator:
        @property
        def identity(self) -> ContextJsonTokenEstimatorIdentity:
            raise AssertionError("upstream failure must not read JSON estimator identity")

        def estimate(self, request: ContextJsonTokenEstimateRequest) -> ContextJsonTokenEstimate:
            raise AssertionError("upstream failure must not invoke JSON estimator")

    result = _produce(failure, FailingOnAccessEstimator())

    assert result is failure


def test_production_preserves_json_estimation_failure_without_response_reclassification() -> None:
    aggregate = _aggregate()

    result = _produce(aggregate, TestJsonEstimator(None))

    assert isinstance(result, ContextJsonTokenEstimationFailure)
    assert result.failure is ContextJsonTokenEstimationFailureCode.MISSING_ESTIMATE
    assert result.source_rendered_context.source_context_sections is aggregate


def test_production_does_not_retry_or_translate_json_estimator_exceptions() -> None:
    failure = RuntimeError("estimation failed")

    class RaisingEstimator:
        def __init__(self) -> None:
            self.calls = 0

        @property
        def identity(self) -> ContextJsonTokenEstimatorIdentity:
            return TEST_ESTIMATOR_IDENTITY

        def estimate(self, request: ContextJsonTokenEstimateRequest) -> ContextJsonTokenEstimate:
            self.calls += 1
            raise failure

    estimator = RaisingEstimator()

    with pytest.raises(RuntimeError) as captured:
        _produce(_aggregate(), estimator)

    assert captured.value is failure
    assert estimator.calls == 1


def test_production_request_is_closed_immutable_and_carries_only_the_aggregate_result() -> None:
    aggregate = _aggregate()
    request = ProduceContextJsonRequest(context_sections_result=aggregate)

    assert request.context_sections_result is aggregate
    assert set(ProduceContextJsonRequest.model_fields) == {"context_sections_result"}

    with pytest.raises(ValidationError):
        ProduceContextJsonRequest.model_validate(
            {"context_sections_result": aggregate, "fallback": "markdown"}
        )
    with pytest.raises(ValidationError):
        request.context_sections_result = aggregate


@pytest.mark.parametrize("invalid", (None, "json", {}, True))
def test_production_request_rejects_values_outside_the_existing_aggregate_result_union(
    invalid: Any,
) -> None:
    with pytest.raises(ValidationError):
        ProduceContextJsonRequest(context_sections_result=invalid)
