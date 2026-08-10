from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.account_context_json_tokens import (
    AccountContextJsonTokensRequest,
    DeterministicContextJsonTokenAccountant,
)
from smc.application.ports.context_json_token_estimator import (
    ContextJsonTokenEstimate,
    ContextJsonTokenEstimateRequest,
)
from smc.application.render_context_json import (
    DeterministicContextJsonRenderer,
    RenderContextJsonRequest,
)
from smc.domain.context_budget import ContextSectionBudgetAllocation
from smc.domain.context_json import RenderedContextJson
from smc.domain.context_json_accounting import (
    CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
    ContextJsonAccountingIdentity,
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimationFailure,
    ContextJsonTokenEstimationFailureCode,
    ContextJsonTokenEstimatorIdentity,
)
from smc.domain.context_sections import AggregatedContextSections
from smc.domain.repository_evidence import (
    RepositoryEvidenceExcerptPlan,
    RepositoryEvidenceRepresentationPlan,
    RepositoryEvidenceSectionBudgetHandoff,
    SerializedRepositoryEvidenceSection,
)
from tests.unit.test_render_context_json import _aggregate, _upstream_failures

TEST_ESTIMATOR_IDENTITY = ContextJsonTokenEstimatorIdentity(
    name="exact_test_json_estimator",
    version=1,
)


class TestJsonEstimator:
    __test__ = False

    def __init__(
        self,
        estimated_tokens: object,
        *,
        response_identity: ContextJsonTokenEstimatorIdentity = TEST_ESTIMATOR_IDENTITY,
        response_source: RenderedContextJson | None = None,
    ) -> None:
        self._estimated_tokens = estimated_tokens
        self._response_identity = response_identity
        self._response_source = response_source
        self.identity_accesses = 0
        self.requests: list[ContextJsonTokenEstimateRequest] = []
        self.estimated_texts: list[str] = []

    @property
    def identity(self) -> ContextJsonTokenEstimatorIdentity:
        self.identity_accesses += 1
        return TEST_ESTIMATOR_IDENTITY

    def estimate(self, request: ContextJsonTokenEstimateRequest) -> ContextJsonTokenEstimate:
        self.requests.append(request)
        self.estimated_texts.append(request.source_rendered_context.text)
        return ContextJsonTokenEstimate(
            estimator_identity=self._response_identity,
            source_rendered_context=self._response_source or request.source_rendered_context,
            estimated_tokens=self._estimated_tokens,  # type: ignore[arg-type]
        )


def _render(source: AggregatedContextSections) -> RenderedContextJson:
    result = DeterministicContextJsonRenderer().render(
        RenderContextJsonRequest.model_construct(context_sections_result=source)
    )
    assert isinstance(result, RenderedContextJson)
    return result


def _accounting_aggregate(maximum_context_tokens: int = 100) -> AggregatedContextSections:
    """Give the JSON renderer fixture the authoritative allocation chain."""

    source = _aggregate()
    evidence = source.sections[4]
    assert isinstance(evidence, SerializedRepositoryEvidenceSection)
    allocation = ContextSectionBudgetAllocation.model_construct(
        maximum_context_tokens=maximum_context_tokens
    )
    handoff = RepositoryEvidenceSectionBudgetHandoff.model_construct(
        source_section_budget_allocation=allocation
    )
    representation_plan = RepositoryEvidenceRepresentationPlan.model_construct(
        source_handoff=handoff
    )
    excerpt_plan = RepositoryEvidenceExcerptPlan.model_construct(
        source_representation_plan=representation_plan
    )
    evidence_with_allocation = evidence.model_copy(update={"source_excerpt_plan": excerpt_plan})
    sections = (*source.sections[:4], evidence_with_allocation, *source.sections[5:])
    return source.model_copy(update={"sections": sections})


def _account(
    rendered: RenderedContextJson,
    estimator: TestJsonEstimator,
) -> ContextJsonTokenAccounting | ContextJsonTokenEstimationFailure:
    result = DeterministicContextJsonTokenAccountant(estimator).account(
        AccountContextJsonTokensRequest(rendering_result=rendered)
    )
    assert isinstance(result, ContextJsonTokenAccounting | ContextJsonTokenEstimationFailure)
    return result


@pytest.mark.parametrize(
    ("estimate", "outcome", "remaining", "excess"),
    (
        (60, ContextJsonBudgetOutcomeCode.WITHIN_BUDGET, 40, None),
        (100, ContextJsonBudgetOutcomeCode.WITHIN_BUDGET, 0, None),
        (101, ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET, None, 1),
    ),
)
def test_accountant_reports_json_budget_outcomes_without_changing_rendering(
    estimate: int,
    outcome: ContextJsonBudgetOutcomeCode,
    remaining: int | None,
    excess: int | None,
) -> None:
    aggregate = _accounting_aggregate(maximum_context_tokens=100)
    rendered = _render(aggregate)
    original_text = rendered.text
    estimator = TestJsonEstimator(estimate)

    result = _account(rendered, estimator)

    assert isinstance(result, ContextJsonTokenAccounting)
    assert result.source_rendered_context is rendered
    assert result.source_rendered_context.source_context_sections is aggregate
    assert result.source_rendered_context.text is original_text
    assert result.accounting_identity is CANONICAL_CONTEXT_JSON_ACCOUNTING_V1
    assert result.estimator_identity is TEST_ESTIMATOR_IDENTITY
    assert result.maximum_context_tokens == 100
    assert result.estimated_tokens == estimate
    assert result.budget_outcome is outcome
    assert result.remaining_tokens == remaining
    assert result.excess_tokens == excess
    assert estimator.identity_accesses == 1
    assert len(estimator.requests) == 1
    assert estimator.requests[0].source_rendered_context is rendered
    assert estimator.estimated_texts == [original_text]
    assert '\\"caf\\u00e9\\"\\\\path\\n' in estimator.estimated_texts[0]
    assert estimator.estimated_texts[0].startswith('{"task":')
    assert estimator.estimated_texts[0].endswith("\n")


def test_accountant_derives_maximum_only_from_preserved_json_source_chain() -> None:
    rendered = _render(_accounting_aggregate(maximum_context_tokens=137))
    result = _account(rendered, TestJsonEstimator(130))

    assert isinstance(result, ContextJsonTokenAccounting)
    assert result.maximum_context_tokens == 137
    assert result.remaining_tokens == 7
    assert set(AccountContextJsonTokensRequest.model_fields) == {"rendering_result"}


@pytest.mark.parametrize("failure", _upstream_failures())
def test_accountant_passes_upstream_failures_without_json_estimator_access(
    failure: object,
) -> None:
    class FailingOnAccessEstimator:
        @property
        def identity(self) -> ContextJsonTokenEstimatorIdentity:
            raise AssertionError("upstream failure must not read JSON estimator identity")

        def estimate(self, request: ContextJsonTokenEstimateRequest) -> ContextJsonTokenEstimate:
            raise AssertionError("upstream failure must not invoke JSON estimator")

    result = DeterministicContextJsonTokenAccountant(FailingOnAccessEstimator()).account(
        AccountContextJsonTokensRequest(rendering_result=failure)  # type: ignore[arg-type]
    )

    assert result is failure


@pytest.mark.parametrize(
    ("response_identity", "source_kind", "estimate", "expected"),
    (
        (
            ContextJsonTokenEstimatorIdentity(name="other_json_estimator", version=1),
            "disconnected",
            None,
            ContextJsonTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "disconnected",
            None,
            ContextJsonTokenEstimationFailureCode.INCONSISTENT_RENDERED_CONTEXT_EVIDENCE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            None,
            ContextJsonTokenEstimationFailureCode.MISSING_ESTIMATE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            True,
            ContextJsonTokenEstimationFailureCode.INVALID_ESTIMATE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            1.5,
            ContextJsonTokenEstimationFailureCode.INVALID_ESTIMATE,
        ),
        (
            TEST_ESTIMATOR_IDENTITY,
            "exact",
            -1,
            ContextJsonTokenEstimationFailureCode.NEGATIVE_ESTIMATE,
        ),
    ),
)
def test_accountant_returns_first_json_estimator_failure_in_defined_order(
    response_identity: ContextJsonTokenEstimatorIdentity,
    source_kind: str,
    estimate: object,
    expected: ContextJsonTokenEstimationFailureCode,
) -> None:
    rendered = _render(_accounting_aggregate())
    response_source = rendered if source_kind == "exact" else rendered.model_copy(deep=True)
    estimator = TestJsonEstimator(
        estimate,
        response_identity=response_identity,
        response_source=response_source,
    )

    result = _account(rendered, estimator)

    assert isinstance(result, ContextJsonTokenEstimationFailure)
    assert result.source_rendered_context is rendered
    assert result.source_rendered_context.source_context_sections is (
        rendered.source_context_sections
    )
    assert result.estimator_identity is TEST_ESTIMATOR_IDENTITY
    assert result.failure is expected
    assert estimator.identity_accesses == 1
    assert len(estimator.requests) == 1


def test_json_contracts_are_closed_immutable_strict_and_versioned() -> None:
    rendered = _render(_accounting_aggregate())
    request = AccountContextJsonTokensRequest(rendering_result=rendered)
    estimate_request = ContextJsonTokenEstimateRequest(source_rendered_context=rendered)
    estimate = ContextJsonTokenEstimate(
        estimator_identity=TEST_ESTIMATOR_IDENTITY,
        source_rendered_context=rendered,
        estimated_tokens=10,
    )
    failure = ContextJsonTokenEstimationFailure(
        source_rendered_context=rendered,
        estimator_identity=TEST_ESTIMATOR_IDENTITY,
        failure=ContextJsonTokenEstimationFailureCode.MISSING_ESTIMATE,
    )
    result = _account(rendered, TestJsonEstimator(10))
    assert isinstance(result, ContextJsonTokenAccounting)

    assert tuple(ContextJsonTokenEstimationFailureCode) == (
        ContextJsonTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY,
        ContextJsonTokenEstimationFailureCode.INCONSISTENT_RENDERED_CONTEXT_EVIDENCE,
        ContextJsonTokenEstimationFailureCode.MISSING_ESTIMATE,
        ContextJsonTokenEstimationFailureCode.INVALID_ESTIMATE,
        ContextJsonTokenEstimationFailureCode.NEGATIVE_ESTIMATE,
    )
    assert tuple(ContextJsonBudgetOutcomeCode) == (
        ContextJsonBudgetOutcomeCode.WITHIN_BUDGET,
        ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET,
    )

    with pytest.raises(ValidationError):
        ContextJsonAccountingIdentity(name="Canonical", version=1)
    with pytest.raises(ValidationError):
        ContextJsonTokenEstimatorIdentity(name="test", version=0)
    with pytest.raises(ValidationError):
        AccountContextJsonTokensRequest.model_validate(
            {"rendering_result": rendered, "maximum_context_tokens": 100}
        )
    with pytest.raises(ValidationError):
        ContextJsonTokenEstimationFailure.model_validate(
            {
                "source_rendered_context": failure.source_rendered_context,
                "estimator_identity": failure.estimator_identity,
                "failure": failure.failure,
                "unknown": "rejected",
            }
        )
    with pytest.raises(ValidationError):
        ContextJsonTokenAccounting.model_validate(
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
        failure.failure = ContextJsonTokenEstimationFailureCode.INVALID_ESTIMATE
    with pytest.raises(ValidationError):
        result.remaining_tokens = 90
    with pytest.raises(ValidationError):
        TEST_ESTIMATOR_IDENTITY.version = 2
    with pytest.raises(FrozenInstanceError):
        estimate_request.source_rendered_context = rendered
    with pytest.raises(FrozenInstanceError):
        estimate.estimated_tokens = 11
    with pytest.raises(TypeError):
        ContextJsonTokenEstimateRequest(  # type: ignore[call-arg]
            source_rendered_context=rendered,
            unknown="rejected",
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    (
        (
            {"accounting_identity": {"name": "canonical_context_json_accounting", "version": 2}},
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
def test_json_accounting_rejects_disconnected_or_inconsistent_evidence(
    changes: dict[str, Any],
    message: str,
) -> None:
    rendered = _render(_accounting_aggregate(maximum_context_tokens=100))
    valid = {
        "source_rendered_context": rendered,
        "accounting_identity": CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
        "estimator_identity": TEST_ESTIMATOR_IDENTITY,
        "maximum_context_tokens": 100,
        "estimated_tokens": 10,
        "budget_outcome": ContextJsonBudgetOutcomeCode.WITHIN_BUDGET,
        "remaining_tokens": 90,
        "excess_tokens": None,
    }

    with pytest.raises(ValidationError, match=message):
        ContextJsonTokenAccounting.model_validate({**valid, **changes})
