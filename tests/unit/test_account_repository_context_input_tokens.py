from __future__ import annotations

from dataclasses import dataclass

import pytest
from pydantic import ValidationError

from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
)
from smc.application.account_repository_context_input_tokens import (
    AccountRepositoryContextInputTokensRequest,
    DeterministicRepositoryContextInputTokenAccountant,
)
from smc.application.estimate_repository_context_input_tokens import (
    DeterministicRepositoryContextInputTokenEstimator,
    EstimateRepositoryContextInputTokensRequest,
)
from smc.application.load_repository_context_inputs import (
    DeterministicRepositoryContextInputLoader,
    LoadRepositoryContextInputsRequest,
)
from smc.application.plan_repository_context_inputs import (
    DeterministicRepositoryContextInputPlanner,
    PlanRepositoryContextInputsRequest,
)
from smc.application.ports.repository_context_content import RepositoryContextContent
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimate,
    RepositoryContextTokenEstimateRequest,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.select_repository_candidates import (
    DeterministicRepositoryCandidateSelector,
    SelectRepositoryCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_input import (
    EstimatedRepositoryContextInputs,
    RepositoryContextBudgetOutcomeCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputTokenAccounting,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure


@dataclass(frozen=True)
class _Estimator:
    @property
    def identity(self) -> RepositoryContextTokenEstimatorIdentity:
        return UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1

    def estimate(
        self,
        request: RepositoryContextTokenEstimateRequest,
    ) -> RepositoryContextTokenEstimate:
        return RepositoryContextTokenEstimate(
            estimator_identity=UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
            candidate_identity=request.candidate_identity,
            relative_path=request.relative_path,
            input_order=request.input_order,
            content=request.content,
            estimated_tokens=request.input_order * 10,
        )


def _artifact(
    identity: str,
    path: str,
    *,
    role: str = "production",
    quality: str = "approved_candidate",
) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": "typescript",
            "artifact_type": "angular_component",
            "classification": {
                "role": role,
                "quality": quality,
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
        }
    )


def _estimated_result(
    *,
    text: str = "Modify customer component",
    artifacts: tuple[RepositoryArtifact, ...] | None = None,
) -> EstimatedRepositoryContextInputs | RepositoryCandidateRetrievalFailure:
    if artifacts is None:
        artifacts = (
            _artifact("artifact-a", "src/customer-a.component.ts"),
            _artifact("artifact-b", "src/customer-b.component.ts"),
            _artifact(
                "artifact-mock",
                "src/customer.mock.ts",
                role="mock",
                quality="forbidden",
            ),
        )
    retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=text, artifacts=artifacts)
    )
    selection = DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest(
            retrieval=retrieval,
            maximum_included_candidates=2,
        )
    )
    plan = DeterministicRepositoryContextInputPlanner().plan(
        PlanRepositoryContextInputsRequest(selection=selection)
    )
    if isinstance(plan, RepositoryCandidateRetrievalFailure):
        return plan

    class _Reader:
        def read(self, relative_path: str) -> RepositoryContextContent:
            return RepositoryContextContent(
                relative_path=relative_path,
                text=f"content:{relative_path}",
            )

    loaded = DeterministicRepositoryContextInputLoader(_Reader()).load(
        LoadRepositoryContextInputsRequest(plan=plan)
    )
    result = DeterministicRepositoryContextInputTokenEstimator(_Estimator()).estimate(
        EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
    )
    assert isinstance(result, EstimatedRepositoryContextInputs)
    return result


def _account(
    estimated: (
        EstimatedRepositoryContextInputs
        | RepositoryContextTokenEstimationFailure
        | RepositoryContextInputLoadingFailure
        | RepositoryCandidateRetrievalFailure
    ),
    maximum: int,
) -> (
    RepositoryContextInputTokenAccounting
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
):
    return DeterministicRepositoryContextInputTokenAccountant().account(
        AccountRepositoryContextInputTokensRequest(
            estimated_inputs=estimated,
            maximum_context_tokens=maximum,
        )
    )


@pytest.mark.parametrize(
    ("maximum", "outcome", "remaining", "excess"),
    (
        (40, RepositoryContextBudgetOutcomeCode.WITHIN_BUDGET, 10, None),
        (30, RepositoryContextBudgetOutcomeCode.WITHIN_BUDGET, 0, None),
        (29, RepositoryContextBudgetOutcomeCode.EXCEEDS_BUDGET, None, 1),
    ),
)
def test_accounting_preserves_complete_estimated_result_and_reports_exact_budget_fit(
    maximum: int,
    outcome: RepositoryContextBudgetOutcomeCode,
    remaining: int | None,
    excess: int | None,
) -> None:
    estimated = _estimated_result()
    assert isinstance(estimated, EstimatedRepositoryContextInputs)

    result = _account(estimated, maximum)

    assert isinstance(result, RepositoryContextInputTokenAccounting)
    assert result.source_estimated_inputs is estimated
    assert result.estimator_identity == estimated.estimator_identity
    assert result.outcome is estimated.outcome
    assert result.estimated_inputs == estimated.estimated_inputs
    assert result.excluded_candidates == estimated.excluded_candidates
    assert result.total_estimated_tokens == 30
    assert result.maximum_context_tokens == maximum
    assert result.budget_outcome is outcome
    assert result.remaining_tokens == remaining
    assert result.excess_tokens == excess


@pytest.mark.parametrize(
    ("text", "artifacts"),
    (
        ("Review customer component", ()),
        (
            "Explain banana orchard",
            (_artifact("artifact-a", "src/customer.component.ts"),),
        ),
    ),
)
def test_empty_index_and_no_match_are_zero_total_within_budget(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
) -> None:
    estimated = _estimated_result(text=text, artifacts=artifacts)
    assert isinstance(estimated, EstimatedRepositoryContextInputs)

    result = _account(estimated, 17)

    assert isinstance(result, RepositoryContextInputTokenAccounting)
    assert result.estimated_inputs == ()
    assert result.total_estimated_tokens == 0
    assert result.budget_outcome is RepositoryContextBudgetOutcomeCode.WITHIN_BUDGET
    assert result.remaining_tokens == 17
    assert result.excess_tokens is None


def test_existing_failures_pass_through_as_the_same_objects() -> None:
    estimated = _estimated_result()
    assert isinstance(estimated, EstimatedRepositoryContextInputs)
    retrieval_failure = _estimated_result(text=" invalid", artifacts=())
    assert isinstance(retrieval_failure, RepositoryCandidateRetrievalFailure)
    loading_failure = RepositoryContextInputLoadingFailure(
        source_plan=estimated.source_loaded_inputs.source_plan,
        failed_input=estimated.source_loaded_inputs.source_plan.planned_inputs[0],
        failure="missing_input",
    )
    estimation_failure = RepositoryContextTokenEstimationFailure(
        source_loaded_inputs=estimated.source_loaded_inputs,
        estimator_identity=estimated.estimator_identity,
        failed_input=estimated.source_loaded_inputs.loaded_inputs[0],
        input_order=1,
        failure="missing_estimate",
    )

    for failure in (retrieval_failure, loading_failure, estimation_failure):
        assert _account(failure, 30) is failure


@pytest.mark.parametrize("maximum", (0, -1, 1.5, True))
def test_request_requires_a_strict_positive_integer_maximum(maximum: object) -> None:
    estimated = _estimated_result()

    with pytest.raises(ValidationError):
        AccountRepositoryContextInputTokensRequest.model_validate(
            {
                "estimated_inputs": estimated,
                "maximum_context_tokens": maximum,
            }
        )


@pytest.mark.parametrize(
    ("change", "message"),
    (
        ({"estimator_identity": {"name": "other", "version": 1}}, "estimator identity"),
        ({"outcome": "no_match"}, "estimated-input outcome"),
        ({"estimated_inputs": ()}, "estimated input order and evidence"),
        ({"excluded_candidates": ()}, "hard-filter exclusion"),
        ({"total_estimated_tokens": 31}, "exact sum"),
        ({"budget_outcome": "exceeds_budget"}, "within-budget evidence"),
        ({"remaining_tokens": 1}, "within-budget evidence"),
        ({"excess_tokens": 1}, "within-budget evidence"),
    ),
)
def test_accounting_contract_rejects_disconnected_or_inconsistent_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    estimated = _estimated_result()
    assert isinstance(estimated, EstimatedRepositoryContextInputs)
    valid = _account(estimated, 40)
    assert isinstance(valid, RepositoryContextInputTokenAccounting)

    with pytest.raises(ValidationError, match=message):
        RepositoryContextInputTokenAccounting.model_validate({**valid.model_dump(), **change})


def test_exceeds_budget_contract_rejects_inconsistent_excess_evidence_and_extra_fields() -> None:
    estimated = _estimated_result()
    assert isinstance(estimated, EstimatedRepositoryContextInputs)
    valid = _account(estimated, 20)
    assert isinstance(valid, RepositoryContextInputTokenAccounting)

    with pytest.raises(ValidationError, match="exceeds-budget evidence"):
        RepositoryContextInputTokenAccounting.model_validate(
            {**valid.model_dump(), "excess_tokens": 11}
        )
    with pytest.raises(ValidationError):
        RepositoryContextInputTokenAccounting.model_validate(
            {**valid.model_dump(), "section_budgets": {}}
        )
