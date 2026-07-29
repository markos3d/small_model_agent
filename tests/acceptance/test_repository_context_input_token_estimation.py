import json
from pathlib import Path

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
    Utf8BytesRepositoryContextTokenEstimator,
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
    RepositoryContextInputLoadingFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
EXPECTED = EXPECTED_ROOT / "phase3-repository-context-input-token-estimation-v1.json"
REPOSITORY = FIXTURE_ROOT / "angular_spring_repository"


def test_versioned_repository_context_input_token_estimation_contract(tmp_path: Path) -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    assert expected["estimator_contract"] == (
        UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1.model_dump(mode="json")
    )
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
    missing_root = tmp_path / "missing-repository"
    missing_root.mkdir()

    results = {
        "bounded_matches": _stable_estimate(matches, maximum=1, root=REPOSITORY),
        "all_matches": _stable_estimate(matches, maximum=5, root=REPOSITORY),
        "empty_index": _stable_estimate(empty_index, maximum=2, root=REPOSITORY),
        "no_match": _stable_estimate(no_match, maximum=2, root=REPOSITORY),
        "missing_input": _stable_estimate(matches, maximum=1, root=missing_root),
        "retrieval_failure": _stable_estimate(failure, maximum=2, root=REPOSITORY),
    }

    assert results == expected["results"]


def _stable_estimate(
    retrieval: object,
    *,
    maximum: int,
    root: Path,
) -> dict[str, object]:
    selection = DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest.model_validate(
            {
                "retrieval": retrieval,
                "maximum_included_candidates": maximum,
            }
        )
    )
    plan = DeterministicRepositoryContextInputPlanner().plan(
        PlanRepositoryContextInputsRequest(selection=selection)
    )
    loaded = DeterministicRepositoryContextInputLoader(
        FilesystemRepositoryContextContentReader(root)
    ).load(LoadRepositoryContextInputsRequest(plan=plan))
    result = DeterministicRepositoryContextInputTokenEstimator(
        Utf8BytesRepositoryContextTokenEstimator()
    ).estimate(EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded))
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return {"kind": "retrieval_failure", **result.model_dump(mode="json")}
    if isinstance(result, RepositoryContextInputLoadingFailure):
        return {
            "kind": "content_loading_failure",
            "candidate_identity": result.failed_input.candidate_identity.model_dump(mode="json"),
            "path": result.failed_input.provenance.path,
            "failure": result.failure.value,
        }
    assert isinstance(result, EstimatedRepositoryContextInputs)
    return {
        "kind": "estimated_context_inputs",
        "estimator": result.estimator_identity.model_dump(mode="json"),
        "outcome": result.outcome.value,
        "estimated_inputs": [
            {
                "candidate_identity": item.candidate_identity.model_dump(mode="json"),
                "provenance": item.provenance.model_dump(mode="json"),
                "lexical_rank": item.lexical_rank,
                "inclusion_reason": item.inclusion_reason.value,
                "content": item.content,
                "input_order": item.input_order,
                "estimated_tokens": item.estimated_tokens,
            }
            for item in result.estimated_inputs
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
