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
from smc.application.run_repository_context_input_pipeline import (
    DeterministicRepositoryContextInputPipelineCoordinator,
    RunRepositoryContextInputPipelineRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadFailureCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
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


def _retrieval(
    *,
    text: str = "Modify customer component",
    artifacts: tuple[RepositoryArtifact, ...] | None = None,
) -> object:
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
    return DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=text, artifacts=artifacts)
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


def _run(
    retrieval: object,
    *,
    reader: _Reader | None = None,
    estimator: _Estimator | None = None,
    maximum_candidates: int = 2,
    maximum_tokens: int = 25,
) -> object:
    coordinator = DeterministicRepositoryContextInputPipelineCoordinator(
        reader or _Reader(),
        estimator or _Estimator(),
    )
    return coordinator.run(
        RunRepositoryContextInputPipelineRequest.model_validate(
            {
                "retrieval": retrieval,
                "maximum_included_candidates": maximum_candidates,
                "maximum_context_tokens": maximum_tokens,
            }
        )
    )


def test_coordinator_composes_existing_stages_and_preserves_the_complete_source_chain() -> None:
    retrieval = _retrieval()
    reader = _Reader()
    estimator = _Estimator()

    result = _run(retrieval, reader=reader, estimator=estimator)

    assert isinstance(result, RepositoryContextInputBudgetSelection)
    accounting = result.source_accounting
    estimated = accounting.source_estimated_inputs
    loaded = estimated.source_loaded_inputs
    plan = loaded.source_plan
    selection = plan.source_selection
    assert selection.source_explanation is retrieval
    assert plan.source_selection is selection
    assert loaded.source_plan is plan
    assert estimated.source_loaded_inputs is loaded
    assert accounting.source_estimated_inputs is estimated
    assert result.source_accounting is accounting
    assert result.estimated_inputs == accounting.estimated_inputs
    assert all(
        selected is accounted
        for selected, accounted in zip(
            result.estimated_inputs,
            accounting.estimated_inputs,
            strict=True,
        )
    )
    assert result.excluded_candidates == retrieval.excluded_candidates
    assert all(
        selected is retrieved
        for selected, retrieved in zip(
            result.excluded_candidates,
            retrieval.excluded_candidates,
            strict=True,
        )
    )
    assert [item.candidate_identity.value for item in result.admitted_inputs] == ["artifact-a"]
    assert [item.candidate_identity.value for item in result.budget_exclusions] == ["artifact-b"]
    assert reader.requests == [
        "src/customer-a.component.ts",
        "src/customer-b.component.ts",
    ]
    assert [request.input_order for request in estimator.requests] == [1, 2]


@pytest.mark.parametrize(
    ("retrieval", "outcome"),
    (
        (_retrieval(artifacts=()), RetrievalTraceOutcomeCode.EMPTY_INDEX),
        (
            _retrieval(
                text="Explain banana orchard",
                artifacts=(_artifact("artifact-a", "src/customer.component.ts"),),
            ),
            RetrievalTraceOutcomeCode.NO_MATCH,
        ),
    ),
)
def test_empty_outcomes_are_successful_empty_final_selections_with_full_budget(
    retrieval: object,
    outcome: RetrievalTraceOutcomeCode,
) -> None:
    result = _run(retrieval, maximum_tokens=123)

    assert isinstance(result, RepositoryContextInputBudgetSelection)
    assert result.outcome is outcome
    assert result.estimated_inputs == ()
    assert result.admitted_inputs == ()
    assert result.budget_exclusions == ()
    assert result.remaining_tokens == 123


def test_retrieval_failure_is_returned_by_identity_without_touching_ports() -> None:
    retrieval = _retrieval(text=" Modify customer component", artifacts=())
    reader = _Reader()
    estimator = _Estimator()

    result = _run(retrieval, reader=reader, estimator=estimator)

    assert isinstance(retrieval, RepositoryCandidateRetrievalFailure)
    assert result is retrieval
    assert reader.requests == []
    assert estimator.requests == []


def test_content_loading_failure_is_not_reclassified_and_prevents_estimation() -> None:
    reader = _Reader(failure=RepositoryContextInputLoadFailureCode.MISSING_INPUT)
    estimator = _Estimator()

    result = _run(_retrieval(), reader=reader, estimator=estimator)

    assert isinstance(result, RepositoryContextInputLoadingFailure)
    assert result.failure is RepositoryContextInputLoadFailureCode.MISSING_INPUT
    assert reader.requests == ["src/customer-a.component.ts"]
    assert estimator.requests == []


def test_token_estimation_failure_is_not_reclassified_and_stops_without_partial_success() -> None:
    estimator = _Estimator(estimates=(None, 20))

    result = _run(_retrieval(), estimator=estimator)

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
def test_coordinator_maxima_are_strict_positive_integers(field: str, value: object) -> None:
    data = {
        "retrieval": _retrieval(artifacts=()),
        "maximum_included_candidates": 2,
        "maximum_context_tokens": 100,
    }
    data[field] = value

    with pytest.raises(ValidationError):
        RunRepositoryContextInputPipelineRequest.model_validate(data)
