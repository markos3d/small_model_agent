import json
from pathlib import Path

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
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
EXPECTED = EXPECTED_ROOT / "phase3-repository-context-input-planning-v1.json"


def test_versioned_repository_context_input_planning_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / expected["candidate_fixture"]).read_text(encoding="utf-8")
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(artifact) for artifact in candidate_fixture["artifacts"]
    )
    coordinator = DeterministicRepositoryCandidateRetrievalCoordinator()
    selector = DeterministicRepositoryCandidateSelector()
    planner = DeterministicRepositoryContextInputPlanner()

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
        "bounded_matches": _stable_plan(planner, selector, matches, maximum=1),
        "all_matches": _stable_plan(planner, selector, matches, maximum=5),
        "empty_index": _stable_plan(planner, selector, empty_index, maximum=2),
        "no_match": _stable_plan(planner, selector, no_match, maximum=2),
        "failure": _stable_plan(planner, selector, failure, maximum=2),
    }

    assert results == expected["results"]


def _stable_plan(
    planner: DeterministicRepositoryContextInputPlanner,
    selector: DeterministicRepositoryCandidateSelector,
    retrieval: object,
    *,
    maximum: int,
) -> dict[str, object]:
    selection = selector.select(
        SelectRepositoryCandidatesRequest.model_validate(
            {
                "retrieval": retrieval,
                "maximum_included_candidates": maximum,
            }
        )
    )
    result = planner.plan(PlanRepositoryContextInputsRequest(selection=selection))
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return {"kind": "failure", **result.model_dump(mode="json")}
    assert isinstance(result, RepositoryContextInputPlan)
    return {
        "kind": "context_input_plan",
        "outcome": result.outcome.value,
        "planned_inputs": [
            {
                "candidate_identity": planned.candidate_identity.model_dump(mode="json"),
                "provenance": planned.provenance.model_dump(mode="json"),
                "lexical_rank": planned.lexical_rank,
                "inclusion_reason": planned.inclusion_reason.value,
            }
            for planned in result.planned_inputs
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
