import json
from pathlib import Path

from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.select_repository_candidates import (
    DeterministicRepositoryCandidateSelector,
    SelectRepositoryCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.retrieval_selection import RepositoryCandidateSelection

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-selection-v1.json"


def test_versioned_repository_candidate_selection_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / expected["candidate_fixture"]).read_text(encoding="utf-8")
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(artifact) for artifact in candidate_fixture["artifacts"]
    )
    coordinator = DeterministicRepositoryCandidateRetrievalCoordinator()
    selector = DeterministicRepositoryCandidateSelector()

    matches = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=candidate_fixture["task"],
            known_feature_modules=tuple(reversed(candidate_fixture["known_feature_modules"])),
            artifacts=tuple(reversed(artifacts)),
        )
    )
    empty_index = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(text=candidate_fixture["task"], artifacts=())
    )
    no_match = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Explain banana orchard",
            artifacts=tuple(reversed(artifacts)),
        )
    )
    failure = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(text=f" {candidate_fixture['task']}", artifacts=())
    )

    results = {
        "bounded_matches": _stable_selection(selector, matches, maximum=1),
        "all_matches": _stable_selection(selector, matches, maximum=5),
        "empty_index": _stable_selection(selector, empty_index, maximum=2),
        "no_match": _stable_selection(selector, no_match, maximum=2),
        "failure": _stable_selection(selector, failure, maximum=2),
    }

    assert results == expected["results"]


def _stable_selection(
    selector: DeterministicRepositoryCandidateSelector,
    retrieval: object,
    *,
    maximum: int,
) -> dict[str, object]:
    request = SelectRepositoryCandidatesRequest.model_validate(
        {
            "retrieval": retrieval,
            "maximum_included_candidates": maximum,
        }
    )
    result = selector.select(request)
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return {"kind": "failure", **result.model_dump(mode="json")}
    assert isinstance(result, RepositoryCandidateSelection)
    return {
        "kind": "selection",
        "outcome": result.outcome.value,
        "maximum_included_candidates": result.maximum_included_candidates,
        "selected": [
            {
                "identity": (
                    candidate.decision.score_decision.filter_decision.candidate.identity.value
                ),
                "path": candidate.decision.score_decision.filter_decision.candidate.provenance.path,
                "rank": candidate.decision.rank,
                "lexical_total": candidate.decision.score_decision.score.total
                if candidate.decision.score_decision.score is not None
                else None,
                "output": candidate.output.value,
                "reason": candidate.reason.value,
            }
            for candidate in result.selected_ranked_candidates
        ],
        "excluded": [
            {
                "identity": (
                    candidate.decision.score_decision.filter_decision.candidate.identity.value
                ),
                "path": candidate.decision.score_decision.filter_decision.candidate.provenance.path,
                "rank": candidate.decision.rank,
                "rank_reason": candidate.decision.reason.value,
                "output": candidate.output.value,
                "reason": candidate.reason.value,
            }
            for candidate in result.excluded_candidates
        ],
    }
