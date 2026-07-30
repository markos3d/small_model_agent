import json
from pathlib import Path

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.account_repository_context_input_tokens import (
    AccountRepositoryContextInputTokensRequest,
    DeterministicRepositoryContextInputTokenAccountant,
    RepositoryContextInputTokenAccountingResult,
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
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimate,
    RepositoryContextTokenEstimateRequest,
    RepositoryContextTokenEstimatorPort,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.select_repository_candidates import (
    DeterministicRepositoryCandidateSelector,
    SelectRepositoryCandidatesRequest,
)
from smc.application.select_repository_context_inputs import (
    DeterministicRepositoryContextInputSelector,
    SelectRepositoryContextInputsRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputTokenAccounting,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateExplanationOutput,
    RepositoryCandidateRetrievalFailure,
)

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
EXPECTED = EXPECTED_ROOT / "phase3-repository-context-input-token-accounting-v1.json"
SELECTION_EXPECTED = EXPECTED_ROOT / "phase3-repository-context-input-budget-selection-v1.json"
REPOSITORY = FIXTURE_ROOT / "angular_spring_repository"


class _MissingEstimateTokenEstimator:
    @property
    def identity(self) -> RepositoryContextTokenEstimatorIdentity:
        return UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1

    def estimate(
        self,
        request: RepositoryContextTokenEstimateRequest,
    ) -> RepositoryContextTokenEstimate:
        return RepositoryContextTokenEstimate(
            estimator_identity=self.identity,
            candidate_identity=request.candidate_identity,
            relative_path=request.relative_path,
            input_order=request.input_order,
            content=request.content,
            estimated_tokens=None,
        )


def test_versioned_repository_context_input_token_accounting_contract(tmp_path: Path) -> None:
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
        "exact_fit": _stable_account(matches, maximum_inputs=1, budget=63, root=REPOSITORY),
        "exceeds_budget": _stable_account(
            matches,
            maximum_inputs=5,
            budget=92,
            root=REPOSITORY,
        ),
        "empty_index": _stable_account(
            empty_index,
            maximum_inputs=2,
            budget=10,
            root=REPOSITORY,
        ),
        "no_match": _stable_account(
            no_match,
            maximum_inputs=2,
            budget=10,
            root=REPOSITORY,
        ),
        "missing_input": _stable_account(
            matches,
            maximum_inputs=1,
            budget=63,
            root=missing_root,
        ),
        "estimation_failure": _stable_account(
            matches,
            maximum_inputs=1,
            budget=63,
            root=REPOSITORY,
            estimator=_MissingEstimateTokenEstimator(),
        ),
        "retrieval_failure": _stable_account(
            failure,
            maximum_inputs=2,
            budget=10,
            root=REPOSITORY,
        ),
    }

    assert results == expected["results"]


def test_versioned_repository_context_input_budget_selection_contract(tmp_path: Path) -> None:
    expected = json.loads(SELECTION_EXPECTED.read_text(encoding="utf-8"))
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
        "within_budget": _stable_select(
            matches,
            maximum_inputs=5,
            budget=100,
            root=REPOSITORY,
        ),
        "prefix_fit": _stable_select(
            matches,
            maximum_inputs=5,
            budget=92,
            root=REPOSITORY,
        ),
        "first_input_exceeds": _stable_select(
            matches,
            maximum_inputs=5,
            budget=62,
            root=REPOSITORY,
        ),
        "empty_index": _stable_select(
            empty_index,
            maximum_inputs=2,
            budget=10,
            root=REPOSITORY,
        ),
        "no_match": _stable_select(
            no_match,
            maximum_inputs=2,
            budget=10,
            root=REPOSITORY,
        ),
        "missing_input": _stable_select(
            matches,
            maximum_inputs=1,
            budget=63,
            root=missing_root,
        ),
        "estimation_failure": _stable_select(
            matches,
            maximum_inputs=1,
            budget=63,
            root=REPOSITORY,
            estimator=_MissingEstimateTokenEstimator(),
        ),
        "retrieval_failure": _stable_select(
            failure,
            maximum_inputs=2,
            budget=10,
            root=REPOSITORY,
        ),
    }

    assert results == expected["results"]


def _stable_account(
    retrieval: object,
    *,
    maximum_inputs: int,
    budget: int,
    root: Path,
    estimator: RepositoryContextTokenEstimatorPort | None = None,
) -> dict[str, object]:
    result = _account_result(
        retrieval,
        maximum_inputs=maximum_inputs,
        budget=budget,
        root=root,
        estimator=estimator,
    )
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return {"kind": "retrieval_failure", **result.model_dump(mode="json")}
    if isinstance(result, RepositoryContextInputLoadingFailure):
        return {
            "kind": "content_loading_failure",
            "candidate_identity": result.failed_input.candidate_identity.model_dump(mode="json"),
            "path": result.failed_input.provenance.path,
            "failure": result.failure.value,
        }
    if isinstance(result, RepositoryContextTokenEstimationFailure):
        return {
            "kind": "token_estimation_failure",
            "estimator": result.estimator_identity.model_dump(mode="json"),
            "candidate_identity": result.failed_input.candidate_identity.model_dump(mode="json"),
            "path": result.failed_input.provenance.path,
            "input_order": result.input_order,
            "failure": result.failure.value,
        }
    assert isinstance(result, RepositoryContextInputTokenAccounting)
    return {
        "kind": "context_input_token_accounting",
        "estimator": result.estimator_identity.model_dump(mode="json"),
        "outcome": result.outcome.value,
        "maximum_context_tokens": result.maximum_context_tokens,
        "total_estimated_tokens": result.total_estimated_tokens,
        "budget_outcome": result.budget_outcome.value,
        "remaining_tokens": result.remaining_tokens,
        "excess_tokens": result.excess_tokens,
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
        "excluded": _stable_hard_filter_exclusions(result.excluded_candidates),
    }


def _account_result(
    retrieval: object,
    *,
    maximum_inputs: int,
    budget: int,
    root: Path,
    estimator: RepositoryContextTokenEstimatorPort | None = None,
) -> RepositoryContextInputTokenAccountingResult:
    selection = DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest.model_validate(
            {
                "retrieval": retrieval,
                "maximum_included_candidates": maximum_inputs,
            }
        )
    )
    plan = DeterministicRepositoryContextInputPlanner().plan(
        PlanRepositoryContextInputsRequest(selection=selection)
    )
    loaded = DeterministicRepositoryContextInputLoader(
        FilesystemRepositoryContextContentReader(root)
    ).load(LoadRepositoryContextInputsRequest(plan=plan))
    token_estimator = estimator or Utf8BytesRepositoryContextTokenEstimator()
    estimated = DeterministicRepositoryContextInputTokenEstimator(token_estimator).estimate(
        EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
    )
    result = DeterministicRepositoryContextInputTokenAccountant().account(
        AccountRepositoryContextInputTokensRequest(
            estimated_inputs=estimated,
            maximum_context_tokens=budget,
        )
    )
    if isinstance(
        result,
        RepositoryCandidateRetrievalFailure
        | RepositoryContextInputLoadingFailure
        | RepositoryContextTokenEstimationFailure,
    ):
        assert result is estimated
    return result


def _stable_select(
    retrieval: object,
    *,
    maximum_inputs: int,
    budget: int,
    root: Path,
    estimator: RepositoryContextTokenEstimatorPort | None = None,
) -> dict[str, object]:
    accounting = _account_result(
        retrieval,
        maximum_inputs=maximum_inputs,
        budget=budget,
        root=root,
        estimator=estimator,
    )
    result = DeterministicRepositoryContextInputSelector().select(
        SelectRepositoryContextInputsRequest.model_validate({"accounting": accounting})
    )
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        assert result is accounting
        return {"kind": "retrieval_failure", **result.model_dump(mode="json")}
    if isinstance(result, RepositoryContextInputLoadingFailure):
        assert result is accounting
        return {
            "kind": "content_loading_failure",
            "candidate_identity": result.failed_input.candidate_identity.model_dump(mode="json"),
            "path": result.failed_input.provenance.path,
            "failure": result.failure.value,
        }
    if isinstance(result, RepositoryContextTokenEstimationFailure):
        assert result is accounting
        return {
            "kind": "token_estimation_failure",
            "estimator": result.estimator_identity.model_dump(mode="json"),
            "candidate_identity": result.failed_input.candidate_identity.model_dump(mode="json"),
            "path": result.failed_input.provenance.path,
            "input_order": result.input_order,
            "failure": result.failure.value,
        }
    assert isinstance(result, RepositoryContextInputBudgetSelection)
    return {
        "kind": "context_input_budget_selection",
        "estimator": result.estimator_identity.model_dump(mode="json"),
        "outcome": result.outcome.value,
        "maximum_context_tokens": result.maximum_context_tokens,
        "total_estimated_tokens": result.total_estimated_tokens,
        "budget_outcome": result.budget_outcome.value,
        "excess_tokens": result.excess_tokens,
        "admitted_estimated_tokens": result.admitted_estimated_tokens,
        "excluded_estimated_tokens": result.excluded_estimated_tokens,
        "remaining_tokens": result.remaining_tokens,
        "estimated_inputs": [
            {
                "identity": item.candidate_identity.value,
                "path": item.provenance.path,
                "input_order": item.input_order,
                "estimated_tokens": item.estimated_tokens,
            }
            for item in result.estimated_inputs
        ],
        "admitted_inputs": [
            {
                "identity": item.candidate_identity.value,
                "path": item.provenance.path,
                "input_order": item.input_order,
                "estimated_tokens": item.estimated_tokens,
            }
            for item in result.admitted_inputs
        ],
        "budget_exclusions": [
            {
                "identity": item.candidate_identity.value,
                "path": item.provenance.path,
                "input_order": item.input_order,
                "estimated_tokens": item.estimated_tokens,
                "preserves_estimated_input": item.estimated_input
                is result.estimated_inputs[item.input_order - 1],
            }
            for item in result.budget_exclusions
        ],
        "hard_filter_exclusions": _stable_hard_filter_exclusions(result.excluded_candidates),
    }


def _stable_hard_filter_exclusions(
    candidates: tuple[RepositoryCandidateExplanationOutput, ...],
) -> list[dict[str, object]]:
    return [
        {
            "identity": candidate.decision.score_decision.filter_decision.candidate.identity.value,
            "path": candidate.decision.score_decision.filter_decision.candidate.provenance.path,
            "rank": candidate.decision.rank,
            "rank_reason": candidate.decision.reason.value,
            "output": candidate.output.value,
            "reason": candidate.reason.value,
        }
        for candidate in candidates
    ]
