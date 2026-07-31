from __future__ import annotations

from dataclasses import dataclass

import pytest
from pydantic import ValidationError

from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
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
from smc.application.plan_repository_evidence_representations import (
    DeterministicRepositoryEvidenceRepresentationPlanner,
    PlanRepositoryEvidenceRepresentationsRequest,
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
from smc.domain.context_budget import ContextSectionBudgetAllocation, ContextSectionIdentity
from smc.domain.context_input import (
    EstimatedRepositoryContextInputs,
    RepositoryContextInputBudgetSelection,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.repository_evidence import (
    ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1,
    RepositoryEvidenceRepresentationKind,
    RepositoryEvidenceRepresentationPlan,
    RepositoryEvidenceSectionBudgetHandoff,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure


def _artifact(identity: str, path: str) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": "typescript",
            "artifact_type": "angular_component",
            "classification": {
                "role": "production",
                "quality": "approved_candidate",
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
        }
    )


@dataclass(frozen=True)
class _Reader:
    def read(self, relative_path: str) -> RepositoryContextContent:
        return RepositoryContextContent(
            relative_path=relative_path,
            text=f"complete:{relative_path}",
        )


@dataclass(frozen=True)
class _Estimator:
    estimates: tuple[int, ...]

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
            estimated_tokens=self.estimates[request.input_order - 1],
        )


def _estimated_inputs(
    estimates: tuple[int, ...] = (20, 19),
) -> EstimatedRepositoryContextInputs:
    artifacts = (
        _artifact("artifact-a", "src/customer-a.component.ts"),
        _artifact("artifact-b", "src/customer-b.component.ts"),
    )
    retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Modify customer component",
            artifacts=artifacts,
        )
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
    loaded = DeterministicRepositoryContextInputLoader(_Reader()).load(
        LoadRepositoryContextInputsRequest(plan=plan)
    )
    estimated = DeterministicRepositoryContextInputTokenEstimator(_Estimator(estimates)).estimate(
        EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
    )
    assert isinstance(estimated, EstimatedRepositoryContextInputs)
    return estimated


def _allocation() -> ContextSectionBudgetAllocation:
    return DeterministicContextSectionBudgetAllocator().allocate(
        AllocateContextSectionBudgetsRequest(
            maximum_tokens=113,
            model_output_reserve_tokens=12,
        )
    )


def test_handoff_preserves_both_sources_and_uses_only_repository_evidence_capacity() -> None:
    allocation = _allocation()
    estimated = _estimated_inputs()

    result = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=allocation,
            estimated_inputs=estimated,
        )
    )

    assert result.source_section_budget_allocation is allocation
    assert result.maximum_tokens == 113
    assert result.maximum_context_tokens == 101
    assert result.repository_evidence_budget.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
    assert result.repository_evidence_capacity_tokens == 38
    selection = result.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert selection.source_accounting.source_estimated_inputs is estimated
    assert selection.maximum_context_tokens == 38
    assert selection.total_estimated_tokens == 39
    assert [item.candidate_identity.value for item in selection.admitted_inputs] == ["artifact-a"]
    assert [item.candidate_identity.value for item in selection.budget_exclusions] == ["artifact-b"]
    assert selection.admitted_inputs[0].content == "complete:src/customer-a.component.ts"
    assert selection.budget_exclusions[0].content == "complete:src/customer-b.component.ts"


def test_handoff_does_not_reselect_after_the_first_whole_input_does_not_fit() -> None:
    allocation = _allocation()
    estimated = _estimated_inputs((39, 1))

    result = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=allocation,
            estimated_inputs=estimated,
        )
    )

    selection = result.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert selection.admitted_inputs == ()
    assert [item.estimated_tokens for item in selection.budget_exclusions] == [39, 1]
    assert selection.remaining_tokens == 38


def test_handoff_preserves_an_existing_repository_input_failure_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=" Modify customer component",
            artifacts=(),
        )
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=failure,
        )
    )

    assert result.repository_context_input_result is failure
    assert result.repository_evidence_capacity_tokens == 38


@pytest.mark.parametrize(
    ("change", "message"),
    (
        ({"maximum_tokens": 114}, "full model window"),
        ({"maximum_context_tokens": 100}, "derived context maximum"),
        ({"repository_evidence_capacity_tokens": 37}, "canonical section allocation"),
    ),
)
def test_handoff_rejects_inconsistent_repeated_budget_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    result = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=_estimated_inputs(),
        )
    )

    with pytest.raises(ValidationError, match=message):
        RepositoryEvidenceSectionBudgetHandoff.model_validate({**result.model_dump(), **change})


def test_handoff_rejects_a_noncanonical_section_budget() -> None:
    result = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=_estimated_inputs(),
        )
    )
    task_budget = result.source_section_budget_allocation.section_budgets[0]

    with pytest.raises(ValidationError, match="canonical section budget"):
        RepositoryEvidenceSectionBudgetHandoff.model_validate(
            {
                **result.model_dump(),
                "repository_evidence_budget": task_budget.model_dump(),
            }
        )


def test_handoff_request_is_closed_frozen_and_preserves_strict_contracts() -> None:
    request = HandoffRepositoryEvidenceSectionBudgetRequest(
        section_budget_allocation=_allocation(),
        estimated_inputs=_estimated_inputs(),
    )

    with pytest.raises(ValidationError):
        HandoffRepositoryEvidenceSectionBudgetRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        HandoffRepositoryEvidenceSectionBudgetRequest.model_validate(
            {**request.model_dump(), "section_budget_allocation": {"maximum_tokens": True}}
        )
    with pytest.raises(ValidationError):
        request.estimated_inputs = _estimated_inputs((1, 1))


def _representation_plan(
    estimates: tuple[int, ...] = (20, 19),
) -> RepositoryEvidenceRepresentationPlan:
    handoff = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=_estimated_inputs(estimates),
        )
    )
    result = DeterministicRepositoryEvidenceRepresentationPlanner().plan(
        PlanRepositoryEvidenceRepresentationsRequest(handoff=handoff)
    )
    assert isinstance(result, RepositoryEvidenceRepresentationPlan)
    return result


def test_representation_plan_preserves_handoff_and_only_projects_admitted_inputs() -> None:
    plan = _representation_plan()
    selection = plan.source_handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)

    assert plan.planner_identity is ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1
    assert plan.maximum_tokens == 113
    assert plan.maximum_context_tokens == 101
    assert plan.repository_evidence_capacity_tokens == 38
    assert plan.planned_representation_tokens == 20
    assert plan.remaining_repository_evidence_tokens == 18
    assert len(plan.planned_representations) == 1
    representation = plan.planned_representations[0]
    assert representation.source_admitted_input is selection.admitted_inputs[0]
    assert representation.representation_kind is RepositoryEvidenceRepresentationKind.FULL_FILE
    assert representation.candidate_identity.value == "artifact-a"
    assert representation.content == "complete:src/customer-a.component.ts"
    assert representation.input_order == 1
    assert representation.representation_order == 1
    assert representation.estimated_tokens == 20
    assert [item.candidate_identity.value for item in selection.budget_exclusions] == ["artifact-b"]
    assert selection.budget_exclusions[0].content == "complete:src/customer-b.component.ts"


def test_representation_plan_does_not_reconsider_a_fully_excluded_suffix() -> None:
    plan = _representation_plan((39, 1))
    selection = plan.source_handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)

    assert plan.planned_representations == ()
    assert plan.planned_representation_tokens == 0
    assert plan.remaining_repository_evidence_tokens == 38
    assert [item.estimated_tokens for item in selection.budget_exclusions] == [39, 1]


def test_representation_planner_passes_existing_failures_through_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=" Modify customer component",
            artifacts=(),
        )
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    handoff = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=failure,
        )
    )

    result = DeterministicRepositoryEvidenceRepresentationPlanner().plan(
        PlanRepositoryEvidenceRepresentationsRequest(handoff=handoff)
    )

    assert result is failure


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {"planner_identity": {"name": "admitted_full_file", "version": 2}},
            "supported planner identity",
        ),
        ({"maximum_tokens": 114}, "full model window"),
        ({"maximum_context_tokens": 100}, "total context maximum"),
        ({"repository_evidence_capacity_tokens": 37}, "repository-evidence capacity"),
        ({"planned_representation_tokens": 19}, "exact representation estimate sum"),
        ({"remaining_repository_evidence_tokens": 17}, "capacity minus planned tokens"),
    ),
)
def test_representation_plan_rejects_inconsistent_accounting_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    plan = _representation_plan()

    with pytest.raises(ValidationError, match=message):
        RepositoryEvidenceRepresentationPlan.model_validate({**plan.model_dump(), **change})


def test_representation_plan_is_closed_frozen_and_rejects_changed_content() -> None:
    plan = _representation_plan()
    representation = plan.planned_representations[0]
    request = PlanRepositoryEvidenceRepresentationsRequest(handoff=plan.source_handoff)

    with pytest.raises(ValidationError):
        RepositoryEvidenceRepresentationPlan.model_validate(
            {**plan.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        PlanRepositoryEvidenceRepresentationsRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError, match="preserve its admitted input unchanged"):
        type(representation).model_validate({**representation.model_dump(), "content": "rewritten"})
    with pytest.raises(ValidationError):
        plan.planned_representation_tokens = 19
    with pytest.raises(ValidationError):
        request.handoff = plan.source_handoff
