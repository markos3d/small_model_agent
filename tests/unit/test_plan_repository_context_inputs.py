from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.plan_repository_context_inputs import (
    DeterministicRepositoryContextInputPlanner,
    PlanRepositoryContextInputsRequest,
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
from smc.domain.context_input import RepositoryContextInputPlan
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalExplanation,
    RepositoryCandidateRetrievalFailure,
)
from smc.domain.retrieval_selection import RepositoryCandidateSelection
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode


def _artifact(
    *,
    identity: str,
    path: str,
    artifact_type: str,
    language: str,
    role: str = "production",
    quality: str = "approved_candidate",
    symbols: tuple[str, ...] = (),
) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": language,
            "artifact_type": artifact_type,
            "classification": {
                "role": role,
                "quality": quality,
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
            "symbols": symbols,
        }
    )


def _retrieve(
    *,
    text: str = "Add server-side filtering to the customer table.",
    artifacts: tuple[RepositoryArtifact, ...] | None = None,
) -> RepositoryCandidateRetrievalExplanation | RepositoryCandidateRetrievalFailure:
    if artifacts is None:
        artifacts = (
            _artifact(
                identity="artifact-service",
                path="src/main/java/example/customer/CustomerService.java",
                artifact_type="spring_service",
                language="java",
                symbols=("CustomerService",),
            ),
            _artifact(
                identity="artifact-component",
                path="src/app/customer/customer-table.component.ts",
                artifact_type="angular_component",
                language="typescript",
                symbols=("CustomerTableComponent",),
            ),
            _artifact(
                identity="artifact-mock",
                path="src/app/customer/mocks/customer.mock.ts",
                artifact_type="typescript_source",
                language="typescript",
                role="mock",
                quality="forbidden",
            ),
        )
    return DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=text,
            known_feature_modules=("customer",),
            artifacts=artifacts,
        )
    )


def _select(
    retrieval: RepositoryCandidateRetrievalExplanation | RepositoryCandidateRetrievalFailure,
    *,
    maximum: int = 2,
) -> RepositoryCandidateSelection | RepositoryCandidateRetrievalFailure:
    return DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest(
            retrieval=retrieval,
            maximum_included_candidates=maximum,
        )
    )


def _plan(
    selection: RepositoryCandidateSelection | RepositoryCandidateRetrievalFailure,
) -> RepositoryContextInputPlan | RepositoryCandidateRetrievalFailure:
    return DeterministicRepositoryContextInputPlanner().plan(
        PlanRepositoryContextInputsRequest(selection=selection)
    )


def test_planner_preserves_selected_order_rank_and_complete_candidate_provenance() -> None:
    selection = _select(_retrieve())
    assert isinstance(selection, RepositoryCandidateSelection)

    result = _plan(selection)

    assert isinstance(result, RepositoryContextInputPlan)
    assert result.source_selection == selection
    assert result.outcome is RetrievalTraceOutcomeCode.MATCHES
    assert [
        (planned.candidate_identity.value, planned.lexical_rank)
        for planned in result.planned_inputs
    ] == [("artifact-component", 1), ("artifact-service", 2)]
    assert result.planned_inputs[0].provenance == (
        selection.selected_ranked_candidates[
            0
        ].decision.score_decision.filter_decision.candidate.provenance
    )
    assert result.planned_inputs[0].provenance.model_dump() == {
        "path": "src/app/customer/customer-table.component.ts",
        "artifact_type": "angular_component",
        "language": "typescript",
        "symbols": ("CustomerTableComponent",),
    }
    assert result.excluded_candidates == selection.excluded_candidates


@pytest.mark.parametrize(
    ("text", "artifacts", "outcome"),
    (
        (
            "Review customer component",
            (),
            RetrievalTraceOutcomeCode.EMPTY_INDEX,
        ),
        (
            "Explain banana orchard",
            (
                _artifact(
                    identity="artifact-component",
                    path="src/customer/customer.component.ts",
                    artifact_type="angular_component",
                    language="typescript",
                ),
            ),
            RetrievalTraceOutcomeCode.NO_MATCH,
        ),
    ),
)
def test_empty_index_and_no_match_are_successful_empty_plans(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
    outcome: RetrievalTraceOutcomeCode,
) -> None:
    selection = _select(_retrieve(text=text, artifacts=artifacts))
    assert isinstance(selection, RepositoryCandidateSelection)

    result = _plan(selection)

    assert isinstance(result, RepositoryContextInputPlan)
    assert result.outcome is outcome
    assert result.planned_inputs == ()
    assert result.excluded_candidates == ()


def test_existing_retrieval_failure_passes_through_as_the_same_object() -> None:
    failure = _select(_retrieve(text=" invalid", artifacts=()))
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = _plan(failure)

    assert result is failure


def test_plan_contract_rejects_changed_order_provenance_or_exclusions() -> None:
    selection = _select(_retrieve())
    assert isinstance(selection, RepositoryCandidateSelection)
    valid = _plan(selection)
    assert isinstance(valid, RepositoryContextInputPlan)
    data = valid.model_dump()
    first, second = data["planned_inputs"]

    with pytest.raises(ValidationError, match="outcome must preserve"):
        RepositoryContextInputPlan.model_validate(
            {**data, "outcome": RetrievalTraceOutcomeCode.NO_MATCH}
        )
    with pytest.raises(ValidationError, match="lexical rank order and provenance"):
        RepositoryContextInputPlan.model_validate({**data, "planned_inputs": (second, first)})
    with pytest.raises(ValidationError, match="lexical rank order and provenance"):
        RepositoryContextInputPlan.model_validate(
            {
                **data,
                "planned_inputs": (
                    {
                        **first,
                        "provenance": {
                            **first["provenance"],
                            "symbols": ("ChangedSymbol",),
                        },
                    },
                    second,
                ),
            }
        )
    with pytest.raises(ValidationError, match="every hard-filter exclusion unchanged"):
        RepositoryContextInputPlan.model_validate({**data, "excluded_candidates": ()})


def test_plan_and_inputs_are_immutable_and_reject_unplanned_metadata() -> None:
    selection = _select(_retrieve(), maximum=1)
    assert isinstance(selection, RepositoryCandidateSelection)
    result = _plan(selection)
    assert isinstance(result, RepositoryContextInputPlan)

    with pytest.raises(ValidationError):
        type(result.planned_inputs[0]).model_validate(
            {
                **result.planned_inputs[0].model_dump(),
                "content": "not allowed",
            }
        )
    with pytest.raises(ValidationError):
        RepositoryContextInputPlan.model_validate({**result.model_dump(), "estimated_tokens": 10})
    with pytest.raises(ValidationError):
        result.outcome = RetrievalTraceOutcomeCode.NO_MATCH
