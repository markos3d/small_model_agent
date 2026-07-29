from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.select_repository_candidates import (
    DeterministicRepositoryCandidateSelector,
    SelectRepositoryCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact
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


def _matching_explanation() -> RepositoryCandidateRetrievalExplanation:
    result = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Add server-side filtering to the customer table.",
            known_feature_modules=("customer",),
            artifacts=(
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
            ),
        )
    )
    assert isinstance(result, RepositoryCandidateRetrievalExplanation)
    return result


def _select(
    retrieval: RepositoryCandidateRetrievalExplanation | RepositoryCandidateRetrievalFailure,
    *,
    maximum: int,
) -> RepositoryCandidateSelection | RepositoryCandidateRetrievalFailure:
    return DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest(
            retrieval=retrieval,
            maximum_included_candidates=maximum,
        )
    )


def test_selector_preserves_the_bounded_lexical_rank_prefix_and_all_exclusions() -> None:
    explanation = _matching_explanation()

    result = _select(explanation, maximum=1)

    assert isinstance(result, RepositoryCandidateSelection)
    assert result.outcome is RetrievalTraceOutcomeCode.MATCHES
    assert result.source_explanation == explanation
    assert result.selected_ranked_candidates == explanation.ranked_included_candidates[:1]
    assert result.selected_ranked_candidates[0].decision.rank == 1
    assert result.excluded_candidates == explanation.excluded_candidates


def test_selector_does_not_renumber_or_reorder_when_limit_exceeds_matches() -> None:
    explanation = _matching_explanation()

    result = _select(explanation, maximum=10)

    assert isinstance(result, RepositoryCandidateSelection)
    assert result.selected_ranked_candidates == explanation.ranked_included_candidates
    assert [candidate.decision.rank for candidate in result.selected_ranked_candidates] == [1, 2]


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
def test_empty_index_and_no_match_are_successful_empty_selections(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
    outcome: RetrievalTraceOutcomeCode,
) -> None:
    retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=text, artifacts=artifacts)
    )
    assert isinstance(retrieval, RepositoryCandidateRetrievalExplanation)

    result = _select(retrieval, maximum=3)

    assert isinstance(result, RepositoryCandidateSelection)
    assert result.outcome is outcome
    assert result.selected_ranked_candidates == ()
    assert result.excluded_candidates == ()


def test_existing_retrieval_failure_passes_through_as_the_same_object() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" invalid", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = _select(failure, maximum=1)

    assert result is failure


@pytest.mark.parametrize("maximum", (0, -1, True, 1.0, "1"))
def test_maximum_included_candidate_count_is_a_strict_positive_integer(
    maximum: object,
) -> None:
    with pytest.raises(ValidationError):
        SelectRepositoryCandidatesRequest.model_validate(
            {
                "retrieval": _matching_explanation(),
                "maximum_included_candidates": maximum,
            }
        )


def test_selection_contract_rejects_changed_rank_prefix_or_exclusions() -> None:
    explanation = _matching_explanation()
    valid = _select(explanation, maximum=1)
    assert isinstance(valid, RepositoryCandidateSelection)
    data = valid.model_dump()

    with pytest.raises(ValidationError, match="bounded lexical rank prefix"):
        RepositoryCandidateSelection.model_validate({**data, "selected_ranked_candidates": ()})
    with pytest.raises(ValidationError, match="every hard-filter exclusion unchanged"):
        RepositoryCandidateSelection.model_validate({**data, "excluded_candidates": ()})
