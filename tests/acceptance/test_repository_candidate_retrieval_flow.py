import json
from pathlib import Path

from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalExplanation,
    RepositoryCandidateRetrievalFailure,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-retrieval-flow-v1.json"


def test_versioned_repository_candidate_retrieval_flow_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / expected["candidate_fixture"]).read_text(encoding="utf-8")
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(artifact) for artifact in candidate_fixture["artifacts"]
    )
    coordinator = DeterministicRepositoryCandidateRetrievalCoordinator()

    matches = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=candidate_fixture["task"],
            known_feature_modules=tuple(reversed(candidate_fixture["known_feature_modules"])),
            artifacts=tuple(reversed(artifacts)),
        )
    )
    empty_index = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=candidate_fixture["task"],
            known_feature_modules=tuple(candidate_fixture["known_feature_modules"]),
            artifacts=(),
        )
    )
    no_match = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Explain banana orchard",
            artifacts=tuple(reversed(artifacts)),
        )
    )
    invalid_task = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(text=f" {candidate_fixture['task']}", artifacts=())
    )
    duplicate_identity = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=candidate_fixture["task"],
            artifacts=(artifacts[1], artifacts[1]),
        )
    )

    results = {
        "matches": _stable_result(matches),
        "empty_index": _stable_result(empty_index),
        "no_match": _stable_result(no_match),
        "invalid_task": _stable_result(invalid_task),
        "duplicate_identity": _stable_result(duplicate_identity),
    }

    assert results == expected["results"]


def _stable_result(
    result: RepositoryCandidateRetrievalExplanation | RepositoryCandidateRetrievalFailure,
) -> dict[str, object]:
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return {"kind": "failure", **result.model_dump(mode="json")}
    return {
        "kind": "success",
        "outcome": result.outcome.value,
        "stage_outcomes": [stage.outcome.value for stage in result.stage_explanations],
        "ranked_identities": [
            output.decision.score_decision.filter_decision.candidate.identity.value
            for output in result.ranked_included_candidates
        ],
        "excluded_identities": [
            output.decision.score_decision.filter_decision.candidate.identity.value
            for output in result.excluded_candidates
        ],
    }
