from __future__ import annotations

from typing import Any, get_args

import pytest
from pydantic import ValidationError

from smc.application.respond_to_context_json_budget import (
    ContextJsonBudgetResponseResult,
    FailClosedContextJsonBudgetResponder,
    RespondToContextJsonBudgetRequest,
)
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_json_accounting import (
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimationFailure,
    ContextJsonTokenEstimationFailureCode,
)
from smc.domain.context_json_budget_response import (
    FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1,
    ContextJsonBudgetExceededFailure,
    ContextJsonBudgetResponseIdentity,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from tests.unit.test_account_context_json_tokens import (
    TEST_ESTIMATOR_IDENTITY,
    TestJsonEstimator,
    _account,
    _accounting_aggregate,
    _render,
)
from tests.unit.test_render_context_json import _upstream_failures


def _accounting(estimated_tokens: int) -> ContextJsonTokenAccounting:
    result = _account(
        _render(_accounting_aggregate(maximum_context_tokens=100)),
        TestJsonEstimator(estimated_tokens),
    )
    assert isinstance(result, ContextJsonTokenAccounting)
    return result


def _respond(accounting_result: object) -> ContextJsonBudgetResponseResult:
    request = RespondToContextJsonBudgetRequest(
        accounting_result=accounting_result,  # type: ignore[arg-type]
    )
    return FailClosedContextJsonBudgetResponder().respond(request)


@pytest.mark.parametrize("estimated_tokens", (99, 100))
def test_within_budget_json_accounting_passes_through_by_identity(
    estimated_tokens: int,
) -> None:
    accounting = _accounting(estimated_tokens)

    result = _respond(accounting)

    assert result is accounting
    assert accounting.budget_outcome is ContextJsonBudgetOutcomeCode.WITHIN_BUDGET


def test_exceeds_budget_produces_one_terminal_json_failure_with_exact_evidence() -> None:
    accounting = _accounting(101)
    rendered = accounting.source_rendered_context
    aggregate = rendered.source_context_sections

    result = _respond(accounting)

    assert isinstance(result, ContextJsonBudgetExceededFailure)
    assert result.response_identity is FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1
    assert result.source_accounting is accounting
    assert result.source_accounting.budget_outcome is ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET
    assert result.source_accounting.source_rendered_context is rendered
    assert result.source_accounting.source_rendered_context.source_context_sections is aggregate
    assert set(ContextJsonBudgetExceededFailure.model_fields) == {
        "response_identity",
        "source_accounting",
    }


@pytest.mark.parametrize("failure", _upstream_failures())
def test_repository_failures_pass_through_by_identity_in_existing_order(failure: object) -> None:
    result = _respond(failure)

    assert result is failure


def test_json_estimation_failure_passes_through_by_identity() -> None:
    rendered = _render(_accounting_aggregate())
    failure = ContextJsonTokenEstimationFailure(
        source_rendered_context=rendered,
        estimator_identity=TEST_ESTIMATOR_IDENTITY,
        failure=ContextJsonTokenEstimationFailureCode.MISSING_ESTIMATE,
    )

    result = _respond(failure)

    assert result is failure


def test_request_and_json_failure_contracts_are_closed_immutable_strict_and_versioned() -> None:
    accounting = _accounting(101)
    request = RespondToContextJsonBudgetRequest(accounting_result=accounting)
    failure = ContextJsonBudgetExceededFailure(
        response_identity=FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1,
        source_accounting=accounting,
    )

    assert request.accounting_result is accounting
    assert tuple(get_args(ContextJsonBudgetResponseResult.__value__)) == (
        ContextJsonTokenAccounting,
        ContextJsonBudgetExceededFailure,
        ContextJsonTokenEstimationFailure,
        RepositoryCandidateRetrievalFailure,
        RepositoryContextInputLoadingFailure,
        RepositoryContextTokenEstimationFailure,
    )
    assert set(RespondToContextJsonBudgetRequest.model_fields) == {"accounting_result"}

    with pytest.raises(ValidationError):
        ContextJsonBudgetResponseIdentity(name="FailClosed", version=1)
    with pytest.raises(ValidationError):
        ContextJsonBudgetResponseIdentity(
            name="fail_closed_context_json_budget_response",
            version=True,
        )
    with pytest.raises(ValidationError):
        RespondToContextJsonBudgetRequest.model_validate(
            {"accounting_result": accounting, "retry": True}
        )
    with pytest.raises(ValidationError):
        ContextJsonBudgetExceededFailure.model_validate(
            {
                "response_identity": failure.response_identity,
                "source_accounting": failure.source_accounting,
                "recovery": "retry",
            }
        )
    with pytest.raises(ValidationError):
        request.accounting_result = accounting
    with pytest.raises(ValidationError):
        failure.source_accounting = accounting
    with pytest.raises(ValidationError):
        FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1.version = 2


@pytest.mark.parametrize(
    ("changes", "message"),
    (
        (
            {
                "response_identity": {
                    "name": "fail_closed_context_json_budget_response",
                    "version": 2,
                }
            },
            "supported response identity",
        ),
        ({"source_accounting": _accounting(100)}, "requires exceeds-budget accounting"),
        ({"source_accounting": {}}, "Input should be an instance"),
    ),
)
def test_json_failure_rejects_unsupported_or_disconnected_evidence(
    changes: dict[str, Any],
    message: str,
) -> None:
    accounting = _accounting(101)
    valid = {
        "response_identity": FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1,
        "source_accounting": accounting,
    }

    with pytest.raises(ValidationError, match=message):
        ContextJsonBudgetExceededFailure.model_validate({**valid, **changes})
