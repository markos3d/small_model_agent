import json
from pathlib import Path

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.allocate_context_section_budgets import (
    AllocateContextSectionBudgetsRequest,
    DeterministicContextSectionBudgetAllocator,
)
from smc.application.estimate_repository_context_input_tokens import (
    DeterministicRepositoryContextInputTokenEstimator,
    EstimateRepositoryContextInputTokensRequest,
)
from smc.application.handoff_repository_evidence_section_budget import (
    DeterministicRepositoryEvidenceSectionBudgetHandoff,
    HandoffRepositoryEvidenceSectionBudgetRequest,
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
    LoadedRepositoryContextInputs,
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputPlan,
)

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
EXPECTED = EXPECTED_ROOT / "phase4-repository-evidence-section-budget-handoff-v1.json"
REPOSITORY = FIXTURE_ROOT / "angular_spring_repository"


def test_versioned_repository_evidence_section_budget_handoff_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    assert expected["schema_version"] == 1
    assert expected["estimator_contract"] == (
        UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1.model_dump(mode="json")
    )
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / expected["candidate_fixture"]).read_text(encoding="utf-8")
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(artifact) for artifact in candidate_fixture["artifacts"]
    )
    retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=candidate_fixture["task"],
            known_feature_modules=tuple(reversed(candidate_fixture["known_feature_modules"])),
            artifacts=tuple(reversed(artifacts)),
        )
    )
    selection = DeterministicRepositoryCandidateSelector().select(
        SelectRepositoryCandidatesRequest(
            retrieval=retrieval,
            maximum_included_candidates=5,
        )
    )
    plan = DeterministicRepositoryContextInputPlanner().plan(
        PlanRepositoryContextInputsRequest(selection=selection)
    )
    assert isinstance(plan, RepositoryContextInputPlan)
    loaded = DeterministicRepositoryContextInputLoader(
        FilesystemRepositoryContextContentReader(REPOSITORY)
    ).load(LoadRepositoryContextInputsRequest(plan=plan))
    assert isinstance(loaded, LoadedRepositoryContextInputs)
    estimated = DeterministicRepositoryContextInputTokenEstimator(
        Utf8BytesRepositoryContextTokenEstimator()
    ).estimate(EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded))
    assert isinstance(estimated, EstimatedRepositoryContextInputs)
    allocation = DeterministicContextSectionBudgetAllocator().allocate(
        AllocateContextSectionBudgetsRequest(
            maximum_tokens=expected["case"]["maximum_tokens"],
            model_output_reserve_tokens=expected["case"]["model_output_reserve_tokens"],
        )
    )

    handoff = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=allocation,
            estimated_inputs=estimated,
        )
    )

    result = handoff.repository_context_input_result
    assert isinstance(result, RepositoryContextInputBudgetSelection)
    assert handoff.source_section_budget_allocation is allocation
    assert handoff.repository_evidence_budget is allocation.section_budgets[4]
    assert result.source_accounting.source_estimated_inputs is estimated
    actual = {
        "maximum_tokens": handoff.maximum_tokens,
        "maximum_context_tokens": handoff.maximum_context_tokens,
        "repository_evidence_budget": handoff.repository_evidence_budget.model_dump(mode="json"),
        "repository_evidence_capacity_tokens": handoff.repository_evidence_capacity_tokens,
        "total_estimated_tokens": result.total_estimated_tokens,
        "admitted_estimated_tokens": result.admitted_estimated_tokens,
        "excluded_estimated_tokens": result.excluded_estimated_tokens,
        "remaining_tokens": result.remaining_tokens,
        "admitted_identities": [item.candidate_identity.value for item in result.admitted_inputs],
        "budget_exclusion_identities": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
        "complete_contents_preserved": [
            item.content for item in (*result.admitted_inputs, *result.budget_exclusions)
        ],
    }
    assert actual == expected["result"]
