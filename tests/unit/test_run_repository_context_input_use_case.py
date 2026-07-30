from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
)
from smc.application.ports.repository_context_content import (
    RepositoryContextContent,
    RepositoryContextContentFailure,
)
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimate,
    RepositoryContextTokenEstimateRequest,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.run_repository_context_input_use_case import (
    DeterministicRepositoryContextInputUseCase,
    RunRepositoryContextInputUseCaseRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadFailureCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
    RetrievalFailureReasonCode,
)
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode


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


def _artifacts() -> tuple[RepositoryArtifact, ...]:
    return (
        _artifact("artifact-a", "src/customer-a.component.ts"),
        _artifact("artifact-b", "src/customer-b.component.ts"),
        _artifact(
            "artifact-mock",
            "src/customer.mock.ts",
            role="mock",
            quality="forbidden",
        ),
    )


@dataclass
class _Reader:
    requests: list[str] = field(default_factory=list)
    failure: RepositoryContextInputLoadFailureCode | None = None

    def read(
        self,
        relative_path: str,
    ) -> RepositoryContextContent | RepositoryContextContentFailure:
        self.requests.append(relative_path)
        if self.failure is not None:
            return RepositoryContextContentFailure(
                relative_path=relative_path,
                failure=self.failure,
            )
        return RepositoryContextContent(
            relative_path=relative_path,
            text=f"content:{relative_path}",
        )


@dataclass
class _Estimator:
    estimates: tuple[int | None, ...] = (10, 20)
    requests: list[RepositoryContextTokenEstimateRequest] = field(default_factory=list)

    @property
    def identity(self) -> RepositoryContextTokenEstimatorIdentity:
        return UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1

    def estimate(
        self,
        request: RepositoryContextTokenEstimateRequest,
    ) -> RepositoryContextTokenEstimate:
        self.requests.append(request)
        return RepositoryContextTokenEstimate(
            estimator_identity=self.identity,
            candidate_identity=request.candidate_identity,
            relative_path=request.relative_path,
            input_order=request.input_order,
            content=request.content,
            estimated_tokens=self.estimates[request.input_order - 1],
        )


def _request(
    *,
    text: str = "Modify customer component",
    artifacts: tuple[RepositoryArtifact, ...] | None = None,
    maximum_candidates: int = 2,
    maximum_tokens: int = 25,
) -> RunRepositoryContextInputUseCaseRequest:
    return RunRepositoryContextInputUseCaseRequest(
        text=text,
        artifacts=_artifacts() if artifacts is None else artifacts,
        known_feature_modules=("customer",),
        maximum_included_candidates=maximum_candidates,
        maximum_context_tokens=maximum_tokens,
    )


def test_use_case_composes_retrieval_and_pipeline_with_complete_source_continuity() -> None:
    reader = _Reader()
    estimator = _Estimator()

    result = DeterministicRepositoryContextInputUseCase(reader, estimator).run(_request())

    assert isinstance(result, RepositoryContextInputBudgetSelection)
    accounting = result.source_accounting
    estimated = accounting.source_estimated_inputs
    loaded = estimated.source_loaded_inputs
    plan = loaded.source_plan
    candidate_selection = plan.source_selection
    retrieval = candidate_selection.source_explanation
    assert retrieval.outcome is RetrievalTraceOutcomeCode.MATCHES
    assert candidate_selection.source_explanation is retrieval
    assert plan.source_selection is candidate_selection
    assert loaded.source_plan is plan
    assert estimated.source_loaded_inputs is loaded
    assert accounting.source_estimated_inputs is estimated
    assert result.source_accounting is accounting
    assert [item.candidate_identity.value for item in result.admitted_inputs] == ["artifact-a"]
    assert [item.candidate_identity.value for item in result.budget_exclusions] == ["artifact-b"]
    assert [
        item.decision.score_decision.filter_decision.candidate.identity.value
        for item in result.excluded_candidates
    ] == ["artifact-mock"]
    assert reader.requests == [
        "src/customer-a.component.ts",
        "src/customer-b.component.ts",
    ]
    assert [request.input_order for request in estimator.requests] == [1, 2]


@pytest.mark.parametrize(
    ("text", "artifacts", "outcome"),
    (
        ("Modify customer component", (), RetrievalTraceOutcomeCode.EMPTY_INDEX),
        ("Explain banana orchard", _artifacts(), RetrievalTraceOutcomeCode.NO_MATCH),
    ),
)
def test_empty_retrieval_outcomes_are_successful_with_the_complete_budget_remaining(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
    outcome: RetrievalTraceOutcomeCode,
) -> None:
    reader = _Reader()
    estimator = _Estimator()

    result = DeterministicRepositoryContextInputUseCase(reader, estimator).run(
        _request(text=text, artifacts=artifacts, maximum_tokens=123)
    )

    assert isinstance(result, RepositoryContextInputBudgetSelection)
    assert result.outcome is outcome
    assert result.estimated_inputs == ()
    assert result.admitted_inputs == ()
    assert result.budget_exclusions == ()
    assert result.remaining_tokens == 123
    assert reader.requests == []
    assert estimator.requests == []


class _FixedFailureRetrievalCoordinator(DeterministicRepositoryCandidateRetrievalCoordinator):
    def __init__(self, failure: RepositoryCandidateRetrievalFailure) -> None:
        self.failure = failure
        self.requests: list[RunRepositoryCandidateRetrievalRequest] = []

    def retrieve(
        self,
        request: RunRepositoryCandidateRetrievalRequest,
    ) -> RepositoryCandidateRetrievalFailure:
        self.requests.append(request)
        return self.failure


def test_retrieval_request_is_forwarded_and_failure_returns_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" invalid", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    retrieval = _FixedFailureRetrievalCoordinator(failure)
    reader = _Reader()
    estimator = _Estimator()
    request = _request()

    result = DeterministicRepositoryContextInputUseCase(
        reader,
        estimator,
        retrieval_coordinator=retrieval,
    ).run(request)

    assert result is failure
    assert failure.reason is RetrievalFailureReasonCode.TASK_TEXT_INVALID
    assert retrieval.requests == [
        RunRepositoryCandidateRetrievalRequest(
            text=request.text,
            artifacts=request.artifacts,
            known_feature_modules=request.known_feature_modules,
        )
    ]
    assert reader.requests == []
    assert estimator.requests == []


def test_content_loading_failure_propagates_without_estimation_or_partial_success() -> None:
    reader = _Reader(failure=RepositoryContextInputLoadFailureCode.MISSING_INPUT)
    estimator = _Estimator()

    result = DeterministicRepositoryContextInputUseCase(reader, estimator).run(_request())

    assert isinstance(result, RepositoryContextInputLoadingFailure)
    assert result.failure is RepositoryContextInputLoadFailureCode.MISSING_INPUT
    assert result.failed_input.candidate_identity.value == "artifact-a"
    assert reader.requests == ["src/customer-a.component.ts"]
    assert estimator.requests == []


def test_token_estimation_failure_propagates_without_partial_success() -> None:
    estimator = _Estimator(estimates=(None, 20))

    result = DeterministicRepositoryContextInputUseCase(_Reader(), estimator).run(_request())

    assert isinstance(result, RepositoryContextTokenEstimationFailure)
    assert result.failed_input.candidate_identity.value == "artifact-a"
    assert result.input_order == 1
    assert len(estimator.requests) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("maximum_included_candidates", 0),
        ("maximum_included_candidates", True),
        ("maximum_context_tokens", 0),
        ("maximum_context_tokens", True),
    ),
)
def test_use_case_maxima_are_strict_positive_integers(field: str, value: object) -> None:
    data = _request().model_dump()
    data[field] = value

    with pytest.raises(ValidationError):
        RunRepositoryContextInputUseCaseRequest.model_validate(data)
