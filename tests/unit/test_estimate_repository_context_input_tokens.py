from __future__ import annotations

from dataclasses import dataclass, field, replace

import pytest
from pydantic import ValidationError

from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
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
    LoadedRepositoryContextInputs,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimationFailureCode,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

OTHER_ESTIMATOR = RepositoryContextTokenEstimatorIdentity(name="other", version=1)


@dataclass
class _Estimator:
    changes: dict[int, dict[str, object]] = field(default_factory=dict)
    calls: list[RepositoryContextTokenEstimateRequest] = field(default_factory=list)

    @property
    def identity(self) -> RepositoryContextTokenEstimatorIdentity:
        return UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1

    def estimate(
        self,
        request: RepositoryContextTokenEstimateRequest,
    ) -> RepositoryContextTokenEstimate:
        self.calls.append(request)
        result = RepositoryContextTokenEstimate(
            estimator_identity=self.identity,
            candidate_identity=request.candidate_identity,
            relative_path=request.relative_path,
            input_order=request.input_order,
            content=request.content,
            estimated_tokens=len(request.content),
        )
        return replace(result, **self.changes.get(request.input_order, {}))


def _artifact(
    identity: str,
    path: str,
    artifact_type: str,
    *,
    role: str = "production",
    quality: str = "approved_candidate",
) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": "typescript",
            "artifact_type": artifact_type,
            "classification": {
                "role": role,
                "quality": quality,
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
        }
    )


def _loading_result(
    *,
    text: str = "Modify customer component",
    artifacts: tuple[RepositoryArtifact, ...] | None = None,
) -> LoadedRepositoryContextInputs | RepositoryCandidateRetrievalFailure:
    if artifacts is None:
        artifacts = (
            _artifact("artifact-a", "src/customer-a.component.ts", "angular_component"),
            _artifact("artifact-b", "src/customer-b.component.ts", "angular_component"),
            _artifact(
                "artifact-mock",
                "src/customer.mock.ts",
                "typescript_source",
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

    result = DeterministicRepositoryContextInputLoader(_Reader()).load(
        LoadRepositoryContextInputsRequest(plan=plan)
    )
    assert isinstance(result, LoadedRepositoryContextInputs)
    return result


def _estimate(
    loaded: LoadedRepositoryContextInputs | RepositoryCandidateRetrievalFailure,
    estimator: _Estimator,
) -> (
    EstimatedRepositoryContextInputs
    | RepositoryContextTokenEstimationFailure
    | RepositoryCandidateRetrievalFailure
):
    return DeterministicRepositoryContextInputTokenEstimator(estimator).estimate(
        EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
    )


def test_estimator_preserves_complete_loaded_result_order_content_and_exclusions() -> None:
    loaded = _loading_result()
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    estimator = _Estimator()

    result = _estimate(loaded, estimator)

    assert isinstance(result, EstimatedRepositoryContextInputs)
    assert result.source_loaded_inputs is loaded
    assert result.estimator_identity == UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1
    assert tuple(item.loaded_input for item in result.estimated_inputs) == loaded.loaded_inputs
    assert [item.input_order for item in result.estimated_inputs] == [1, 2]
    assert result.excluded_candidates == loaded.excluded_candidates
    for estimated, source in zip(result.estimated_inputs, loaded.loaded_inputs, strict=True):
        assert estimated.candidate_identity == source.candidate_identity
        assert estimated.provenance == source.provenance
        assert estimated.lexical_rank == source.lexical_rank
        assert estimated.inclusion_reason == source.inclusion_reason
        assert estimated.content == source.content
        assert estimated.estimated_tokens == len(source.content)


@pytest.mark.parametrize(
    ("text", "artifacts"),
    (
        ("Review customer component", ()),
        (
            "Explain banana orchard",
            (_artifact("artifact-a", "src/customer.component.ts", "angular_component"),),
        ),
    ),
)
def test_empty_index_and_no_match_are_successful_empty_estimated_results(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
) -> None:
    loaded = _loading_result(text=text, artifacts=artifacts)
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    estimator = _Estimator()

    result = _estimate(loaded, estimator)

    assert isinstance(result, EstimatedRepositoryContextInputs)
    assert result.source_loaded_inputs is loaded
    assert result.estimated_inputs == ()
    assert result.excluded_candidates == ()
    assert estimator.calls == []


def test_existing_retrieval_failure_passes_through_as_same_object() -> None:
    failure = _loading_result(text=" invalid", artifacts=())
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    estimator = _Estimator()

    result = _estimate(failure, estimator)

    assert result is failure
    assert estimator.calls == []


def test_existing_loading_failure_passes_through_as_same_object() -> None:
    loaded = _loading_result()
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    failure = RepositoryContextInputLoadingFailure(
        source_plan=loaded.source_plan,
        failed_input=loaded.source_plan.planned_inputs[0],
        failure="missing_input",
    )
    estimator = _Estimator()

    result = DeterministicRepositoryContextInputTokenEstimator(estimator).estimate(
        EstimateRepositoryContextInputTokensRequest(loaded_inputs=failure)
    )

    assert result is failure
    assert estimator.calls == []


@pytest.mark.parametrize(
    ("changes", "failure"),
    (
        (
            {"estimator_identity": OTHER_ESTIMATOR},
            RepositoryContextTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY,
        ),
        (
            {
                "candidate_identity": {
                    "source": "repository_artifact",
                    "value": "other",
                }
            },
            RepositoryContextTokenEstimationFailureCode.INCONSISTENT_CANDIDATE_IDENTITY,
        ),
        (
            {"relative_path": "src/other.ts"},
            RepositoryContextTokenEstimationFailureCode.INCONSISTENT_PATH_EVIDENCE,
        ),
        (
            {"input_order": 2},
            RepositoryContextTokenEstimationFailureCode.INCONSISTENT_ORDER_EVIDENCE,
        ),
        (
            {"content": "different"},
            RepositoryContextTokenEstimationFailureCode.INCONSISTENT_CONTENT_EVIDENCE,
        ),
        (
            {"estimated_tokens": None},
            RepositoryContextTokenEstimationFailureCode.MISSING_ESTIMATE,
        ),
        (
            {"estimated_tokens": -1},
            RepositoryContextTokenEstimationFailureCode.NEGATIVE_ESTIMATE,
        ),
        (
            {"estimated_tokens": 1.5},
            RepositoryContextTokenEstimationFailureCode.INVALID_ESTIMATE,
        ),
        (
            {"estimated_tokens": True},
            RepositoryContextTokenEstimationFailureCode.INVALID_ESTIMATE,
        ),
    ),
)
def test_inconsistent_or_invalid_estimator_evidence_is_a_closed_first_failure(
    changes: dict[str, object],
    failure: RepositoryContextTokenEstimationFailureCode,
) -> None:
    loaded = _loading_result()
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    estimator = _Estimator(changes={1: changes})

    result = _estimate(loaded, estimator)

    assert isinstance(result, RepositoryContextTokenEstimationFailure)
    assert result.source_loaded_inputs is loaded
    assert result.failed_input == loaded.loaded_inputs[0]
    assert result.input_order == 1
    assert result.failure is failure
    assert len(estimator.calls) == 1


def test_second_input_failure_returns_no_partial_successful_result() -> None:
    loaded = _loading_result()
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    estimator = _Estimator(changes={2: {"estimated_tokens": None}})

    result = _estimate(loaded, estimator)

    assert isinstance(result, RepositoryContextTokenEstimationFailure)
    assert result.failed_input == loaded.loaded_inputs[1]
    assert result.input_order == 2
    assert result.failure is RepositoryContextTokenEstimationFailureCode.MISSING_ESTIMATE
    assert [call.input_order for call in estimator.calls] == [1, 2]


def test_estimated_contract_rejects_changed_source_order_estimator_and_exclusions() -> None:
    loaded = _loading_result()
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    valid = _estimate(loaded, _Estimator())
    assert isinstance(valid, EstimatedRepositoryContextInputs)
    data = valid.model_dump()
    first, second = data["estimated_inputs"]

    with pytest.raises(ValidationError, match="preserve its loaded input unchanged"):
        type(valid.estimated_inputs[0]).model_validate(
            {**first, "content": f"{first['content']} changed"}
        )
    with pytest.raises(ValidationError, match="loaded input order and identity"):
        EstimatedRepositoryContextInputs.model_validate(
            {**data, "estimated_inputs": (second, first)}
        )
    with pytest.raises(ValidationError, match="one estimator identity"):
        EstimatedRepositoryContextInputs.model_validate(
            {
                **data,
                "estimated_inputs": (
                    {**first, "estimator_identity": OTHER_ESTIMATOR.model_dump()},
                    second,
                ),
            }
        )
    with pytest.raises(ValidationError, match="every hard-filter exclusion unchanged"):
        EstimatedRepositoryContextInputs.model_validate({**data, "excluded_candidates": ()})
    with pytest.raises(ValidationError):
        EstimatedRepositoryContextInputs.model_validate({**data, "budget": 100})
