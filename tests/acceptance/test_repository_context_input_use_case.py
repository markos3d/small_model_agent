import json
from pathlib import Path

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimate,
    RepositoryContextTokenEstimateRequest,
)
from smc.application.run_repository_context_input_use_case import (
    DeterministicRepositoryContextInputUseCase,
    RunRepositoryContextInputUseCaseRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
EXPECTED = EXPECTED_ROOT / "phase3-repository-context-input-use-case-v1.json"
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


def test_versioned_repository_context_input_use_case_contract(tmp_path: Path) -> None:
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
    common = {
        "known_feature_modules": tuple(reversed(candidate_fixture["known_feature_modules"])),
        "maximum_included_candidates": expected["maximum_included_candidates"],
    }
    missing_root = tmp_path / "missing-repository"
    missing_root.mkdir()

    results = {
        "prefix_fit": _stable_run(
            text=candidate_fixture["task"],
            artifacts=tuple(reversed(artifacts)),
            root=REPOSITORY,
            maximum=92,
            **common,
        ),
        "empty_index": _stable_run(
            text=candidate_fixture["task"],
            artifacts=(),
            root=REPOSITORY,
            maximum=10,
            **common,
        ),
        "no_match": _stable_run(
            text="Explain banana orchard",
            artifacts=tuple(reversed(artifacts)),
            root=REPOSITORY,
            maximum=10,
            **common,
        ),
        "missing_input": _stable_run(
            text=candidate_fixture["task"],
            artifacts=tuple(reversed(artifacts)),
            root=missing_root,
            maximum=92,
            **common,
        ),
        "estimation_failure": _stable_run(
            text=candidate_fixture["task"],
            artifacts=tuple(reversed(artifacts)),
            root=REPOSITORY,
            maximum=92,
            estimator=_MissingEstimateTokenEstimator(),
            **common,
        ),
        "retrieval_failure": _stable_run(
            text=f" {candidate_fixture['task']}",
            artifacts=(),
            root=REPOSITORY,
            maximum=10,
            **common,
        ),
    }

    assert results == expected["results"]


def _stable_run(
    *,
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
    known_feature_modules: tuple[str, ...],
    maximum_included_candidates: int,
    root: Path,
    maximum: int,
    estimator: Utf8BytesRepositoryContextTokenEstimator
    | _MissingEstimateTokenEstimator
    | None = None,
) -> dict[str, object]:
    result = DeterministicRepositoryContextInputUseCase(
        FilesystemRepositoryContextContentReader(root),
        estimator or Utf8BytesRepositoryContextTokenEstimator(),
    ).run(
        RunRepositoryContextInputUseCaseRequest(
            text=text,
            artifacts=artifacts,
            known_feature_modules=known_feature_modules,
            maximum_included_candidates=maximum_included_candidates,
            maximum_context_tokens=maximum,
        )
    )
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return {"kind": "retrieval_failure", "reason": result.reason.value}
    if isinstance(result, RepositoryContextInputLoadingFailure):
        retrieval = result.source_plan.source_selection.source_explanation
        return {
            "kind": "content_loading_failure",
            "retrieval_outcome": retrieval.outcome.value,
            "identity": result.failed_input.candidate_identity.value,
            "path": result.failed_input.provenance.path,
            "failure": result.failure.value,
        }
    if isinstance(result, RepositoryContextTokenEstimationFailure):
        retrieval = result.source_loaded_inputs.source_plan.source_selection.source_explanation
        return {
            "kind": "token_estimation_failure",
            "retrieval_outcome": retrieval.outcome.value,
            "identity": result.failed_input.candidate_identity.value,
            "path": result.failed_input.provenance.path,
            "input_order": result.input_order,
            "failure": result.failure.value,
        }

    assert isinstance(result, RepositoryContextInputBudgetSelection)
    loaded_inputs = result.source_accounting.source_estimated_inputs.source_loaded_inputs
    retrieval = loaded_inputs.source_plan.source_selection.source_explanation
    return {
        "kind": "context_input_budget_selection",
        "outcome": result.outcome.value,
        "stage_outcomes": [stage.outcome.value for stage in retrieval.stage_explanations],
        "maximum_context_tokens": result.maximum_context_tokens,
        "total_estimated_tokens": result.total_estimated_tokens,
        "remaining_tokens": result.remaining_tokens,
        "estimated_identities": [item.candidate_identity.value for item in result.estimated_inputs],
        "admitted_identities": [item.candidate_identity.value for item in result.admitted_inputs],
        "budget_exclusion_identities": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
        "hard_filter_exclusion_identities": [
            item.decision.score_decision.filter_decision.candidate.identity.value
            for item in result.excluded_candidates
        ],
    }
