from __future__ import annotations

from typing import Any, get_args

import pytest
from pydantic import ValidationError

from smc.application.respond_to_context_markdown_budget import (
    ContextMarkdownBudgetResponseResult,
    FailClosedContextMarkdownBudgetResponder,
    RespondToContextMarkdownBudgetRequest,
)
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_markdown_accounting import (
    ContextMarkdownBudgetOutcomeCode,
    ContextMarkdownTokenAccounting,
    ContextMarkdownTokenEstimationFailure,
    ContextMarkdownTokenEstimationFailureCode,
)
from smc.domain.context_markdown_budget_response import (
    FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1,
    ContextMarkdownBudgetExceededFailure,
    ContextMarkdownBudgetResponseIdentity,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from tests.unit.test_account_context_markdown_tokens import (
    TEST_ESTIMATOR_IDENTITY,
    TestMarkdownEstimator,
    _account,
)
from tests.unit.test_render_context_markdown import _aggregate, _render, _upstream_failures


def _accounting(estimated_tokens: int) -> ContextMarkdownTokenAccounting:
    result = _account(
        _render(_aggregate(maximum_context_tokens=100)),
        TestMarkdownEstimator(estimated_tokens),
    )
    assert isinstance(result, ContextMarkdownTokenAccounting)
    return result


def _respond(accounting_result: object) -> ContextMarkdownBudgetResponseResult:
    request = RespondToContextMarkdownBudgetRequest(
        accounting_result=accounting_result,  # type: ignore[arg-type]
    )
    return FailClosedContextMarkdownBudgetResponder().respond(request)


@pytest.mark.parametrize("estimated_tokens", (99, 100))
def test_within_budget_accounting_passes_through_by_identity(estimated_tokens: int) -> None:
    accounting = _accounting(estimated_tokens)

    result = _respond(accounting)

    assert result is accounting
    assert accounting.budget_outcome is ContextMarkdownBudgetOutcomeCode.WITHIN_BUDGET


def test_exceeds_budget_produces_one_terminal_failure_with_exact_evidence() -> None:
    accounting = _accounting(101)
    rendered = accounting.source_rendered_context
    aggregate = rendered.source_context_sections

    result = _respond(accounting)

    assert isinstance(result, ContextMarkdownBudgetExceededFailure)
    assert result.response_identity is FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1
    assert result.source_accounting is accounting
    assert result.source_accounting.budget_outcome is (
        ContextMarkdownBudgetOutcomeCode.EXCEEDS_BUDGET
    )
    assert result.source_accounting.source_rendered_context is rendered
    assert result.source_accounting.source_rendered_context.source_context_sections is aggregate
    assert set(ContextMarkdownBudgetExceededFailure.model_fields) == {
        "response_identity",
        "source_accounting",
    }


@pytest.mark.parametrize("failure", _upstream_failures())
def test_repository_failures_pass_through_by_identity_in_existing_order(failure: object) -> None:
    result = _respond(failure)

    assert result is failure


def test_markdown_estimation_failure_passes_through_by_identity() -> None:
    rendered = _render(_aggregate())
    failure = ContextMarkdownTokenEstimationFailure(
        source_rendered_context=rendered,
        estimator_identity=TEST_ESTIMATOR_IDENTITY,
        failure=ContextMarkdownTokenEstimationFailureCode.MISSING_ESTIMATE,
    )

    result = _respond(failure)

    assert result is failure


def test_request_and_failure_contracts_are_closed_immutable_strict_and_versioned() -> None:
    accounting = _accounting(101)
    request = RespondToContextMarkdownBudgetRequest(accounting_result=accounting)
    failure = ContextMarkdownBudgetExceededFailure(
        response_identity=FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1,
        source_accounting=accounting,
    )

    assert request.accounting_result is accounting
    assert tuple(get_args(ContextMarkdownBudgetResponseResult.__value__)) == (
        ContextMarkdownTokenAccounting,
        ContextMarkdownBudgetExceededFailure,
        ContextMarkdownTokenEstimationFailure,
        RepositoryCandidateRetrievalFailure,
        RepositoryContextInputLoadingFailure,
        RepositoryContextTokenEstimationFailure,
    )
    assert set(RespondToContextMarkdownBudgetRequest.model_fields) == {"accounting_result"}

    with pytest.raises(ValidationError):
        ContextMarkdownBudgetResponseIdentity(name="FailClosed", version=1)
    with pytest.raises(ValidationError):
        ContextMarkdownBudgetResponseIdentity(
            name="fail_closed_context_markdown_budget_response",
            version=True,
        )
    with pytest.raises(ValidationError):
        RespondToContextMarkdownBudgetRequest.model_validate(
            {"accounting_result": accounting, "retry": True}
        )
    with pytest.raises(ValidationError):
        ContextMarkdownBudgetExceededFailure.model_validate(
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
        FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1.version = 2


@pytest.mark.parametrize(
    ("changes", "message"),
    (
        (
            {
                "response_identity": {
                    "name": "fail_closed_context_markdown_budget_response",
                    "version": 2,
                }
            },
            "supported response identity",
        ),
        ({"source_accounting": _accounting(100)}, "requires exceeds-budget accounting"),
        ({"source_accounting": {}}, "Input should be an instance"),
    ),
)
def test_failure_rejects_unsupported_or_disconnected_evidence(
    changes: dict[str, Any],
    message: str,
) -> None:
    accounting = _accounting(101)
    valid = {
        "response_identity": FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1,
        "source_accounting": accounting,
    }

    with pytest.raises(ValidationError, match=message):
        ContextMarkdownBudgetExceededFailure.model_validate({**valid, **changes})
