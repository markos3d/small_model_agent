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
from smc.application.build_stored_context_packet import (
    BuildStoredContextPacketRequest,
    DeterministicStoredContextPacketBuilder,
)
from smc.application.estimate_repository_context_input_tokens import (
    DeterministicRepositoryContextInputTokenEstimator,
    EstimateRepositoryContextInputTokensRequest,
)
from smc.application.excerpt_repository_evidence_files import (
    DeterministicRepositoryEvidenceFileExcerpter,
    ExcerptRepositoryEvidenceFilesRequest,
)
from smc.application.explain_context import (
    DeterministicContextExplainer,
    ExplainContextRequest,
)
from smc.application.handoff_repository_evidence_section_budget import (
    DeterministicRepositoryEvidenceSectionBudgetHandoff,
    HandoffRepositoryEvidenceSectionBudgetRequest,
)
from smc.application.load_repository_context_inputs import (
    DeterministicRepositoryContextInputLoader,
    LoadRepositoryContextInputsRequest,
)
from smc.application.plan_context_task_section import (
    DeterministicContextTaskSectionPlanner,
    PlanContextTaskSectionRequest,
)
from smc.application.plan_output_contract_section import (
    DeterministicOutputContractSectionPlanner,
    PlanOutputContractSectionRequest,
)
from smc.application.plan_repository_context_inputs import (
    DeterministicRepositoryContextInputPlanner,
    PlanRepositoryContextInputsRequest,
)
from smc.application.plan_repository_evidence_representations import (
    DeterministicRepositoryEvidenceRepresentationPlanner,
    PlanRepositoryEvidenceRepresentationsRequest,
)
from smc.application.plan_repository_warnings_section import (
    DeterministicRepositoryWarningsSectionPlanner,
    PlanRepositoryWarningsSectionRequest,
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
from smc.application.serialize_context import (
    DeterministicContextSerializer,
    SerializeContextRequest,
)
from smc.application.serialize_context_task_section import (
    DeterministicContextTaskSectionSerializer,
    SerializeContextTaskSectionRequest,
)
from smc.application.serialize_output_contract import (
    DeterministicOutputContractSerializer,
    SerializeOutputContractRequest,
)
from smc.application.serialize_repository_evidence import (
    DeterministicRepositoryEvidenceSerializer,
    SerializeRepositoryEvidenceRequest,
)
from smc.application.serialize_repository_warnings import (
    DeterministicRepositoryWarningsSerializer,
    SerializeRepositoryWarningsRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context import CANONICAL_CONTEXT_SERIALIZER_V1, SerializedContext
from smc.domain.context_budget import ContextSectionBudgetAllocation, ContextSectionIdentity
from smc.domain.context_explanation import (
    CANONICAL_CONTEXT_EXPLAINER_V1,
    ContextExplanation,
)
from smc.domain.context_input import (
    EstimatedRepositoryContextInputs,
    RepositoryContextInputBudgetSelection,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.context_task import (
    CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
    CONTEXT_TASK_SECTION_PLANNER_V1,
    ContextTaskSectionPlan,
    SerializedContextTaskSection,
    serialized_context_task_classification,
)
from smc.domain.output_contract import (
    CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1,
    CONTEXT_ONLY_OUTPUT_CONTRACT_PLANNER_V1,
    OutputContractSectionPlan,
    OutputProhibitionDirective,
    OutputProhibitionIdentity,
    RequiredResponseElementDirective,
    RequiredResponseElementIdentity,
    SerializedOutputContractSection,
    SerializedOutputProhibitionDirective,
    SerializedRequiredResponseElementDirective,
)
from smc.domain.repository_evidence import (
    ADMITTED_FULL_FILE_LINE_EXCERPTER_V1,
    ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1,
    CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1,
    CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1,
    HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1,
    PlannedRepositoryWarning,
    RepositoryEvidenceExcerptKind,
    RepositoryEvidenceExcerptPlan,
    RepositoryEvidenceLineRange,
    RepositoryEvidenceRepresentationKind,
    RepositoryEvidenceRepresentationPlan,
    RepositoryEvidenceSectionBudgetHandoff,
    RepositoryWarningsSectionPlan,
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningItem,
    SerializedRepositoryWarningsSection,
    repository_evidence_line_count,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.stored_context_packet import (
    CANONICAL_STORED_CONTEXT_PACKET_V1,
    StoredContextPacket,
)


def _artifact(
    identity: str,
    path: str,
    *,
    role: str = "production",
    quality: str = "approved_candidate",
) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": "typescript",
            "artifact_type": "angular_component",
            "classification": {
                "role": role,
                "quality": quality,
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
        }
    )


@dataclass(frozen=True)
class _Reader:
    content: str | None = None

    def read(self, relative_path: str) -> RepositoryContextContent:
        return RepositoryContextContent(
            relative_path=relative_path,
            text=(f"complete:{relative_path}" if self.content is None else self.content),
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
    content: str | None = None,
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
    loaded = DeterministicRepositoryContextInputLoader(_Reader(content)).load(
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
    content: str | None = None,
) -> RepositoryEvidenceRepresentationPlan:
    handoff = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=_estimated_inputs(estimates, content),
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


def _excerpt_plan(
    estimates: tuple[int, ...] = (20, 19),
    content: str | None = None,
) -> RepositoryEvidenceExcerptPlan:
    representation_plan = _representation_plan(estimates, content)
    result = DeterministicRepositoryEvidenceFileExcerpter().excerpt(
        ExcerptRepositoryEvidenceFilesRequest(
            representation_result=representation_plan,
        )
    )
    assert isinstance(result, RepositoryEvidenceExcerptPlan)
    return result


def test_excerpt_plan_preserves_the_complete_representation_plan_and_accounting() -> None:
    plan = _excerpt_plan()
    representation_plan = plan.source_representation_plan
    selection = representation_plan.source_handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)

    assert plan.excerpting_identity is ADMITTED_FULL_FILE_LINE_EXCERPTER_V1
    assert plan.estimator_identity == selection.estimator_identity
    assert plan.maximum_tokens == 113
    assert plan.maximum_context_tokens == 101
    assert plan.repository_evidence_capacity_tokens == 38
    assert plan.planned_representation_tokens == 20
    assert plan.excerpt_tokens == 20
    assert plan.remaining_repository_evidence_tokens == 18
    assert len(plan.excerpts) == 1
    excerpt = plan.excerpts[0]
    representation = representation_plan.planned_representations[0]
    assert excerpt.source_representation is representation
    assert excerpt.excerpt_kind is RepositoryEvidenceExcerptKind.FULL_FILE_LINE_RANGE
    assert excerpt.candidate_identity == representation.candidate_identity
    assert excerpt.provenance == representation.provenance
    assert excerpt.lexical_rank == representation.lexical_rank
    assert excerpt.inclusion_reason is representation.inclusion_reason
    assert excerpt.content == representation.content
    assert excerpt.input_order == representation.input_order
    assert excerpt.representation_order == representation.representation_order
    assert excerpt.excerpt_order == 1
    assert excerpt.line_range == RepositoryEvidenceLineRange(
        source_line_count=1,
        start_line=1,
        end_line=1,
        excerpt_line_count=1,
    )
    assert excerpt.estimator_identity == selection.estimator_identity
    assert excerpt.estimated_tokens == representation.estimated_tokens
    assert [item.estimated_tokens for item in selection.budget_exclusions] == [19]


def test_excerpt_plan_preserves_empty_admitted_prefix_and_existing_failures() -> None:
    empty_plan = _excerpt_plan((39, 1))
    assert empty_plan.excerpts == ()
    assert empty_plan.planned_representation_tokens == 0
    assert empty_plan.excerpt_tokens == 0
    assert empty_plan.remaining_repository_evidence_tokens == 38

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
    representation_result = DeterministicRepositoryEvidenceRepresentationPlanner().plan(
        PlanRepositoryEvidenceRepresentationsRequest(handoff=handoff)
    )

    result = DeterministicRepositoryEvidenceFileExcerpter().excerpt(
        ExcerptRepositoryEvidenceFilesRequest(
            representation_result=representation_result,
        )
    )

    assert result is failure


def test_excerpt_plan_records_complete_zero_line_evidence_for_an_empty_file() -> None:
    plan = _excerpt_plan((0, 39), "")

    assert len(plan.excerpts) == 1
    excerpt = plan.excerpts[0]
    assert excerpt.content == ""
    assert excerpt.line_range == RepositoryEvidenceLineRange(
        source_line_count=0,
        start_line=None,
        end_line=None,
        excerpt_line_count=0,
    )
    assert excerpt.estimated_tokens == 0
    assert plan.planned_representation_tokens == 0
    assert plan.excerpt_tokens == 0
    assert plan.remaining_repository_evidence_tokens == 38


@pytest.mark.parametrize(
    ("content", "expected"),
    (
        ("", 0),
        ("one", 1),
        ("one\n", 1),
        ("one\ntwo", 2),
        ("one\ntwo\n", 2),
        ("\n", 1),
    ),
)
def test_excerpt_line_count_is_exact_for_lf_delimited_physical_lines(
    content: str,
    expected: int,
) -> None:
    assert repository_evidence_line_count(content) == expected


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {"excerpting_identity": {"name": "admitted_full_file_lines", "version": 2}},
            "supported excerpting identity",
        ),
        ({"maximum_tokens": 114}, "full model window"),
        ({"maximum_context_tokens": 100}, "total context maximum"),
        ({"repository_evidence_capacity_tokens": 37}, "repository-evidence capacity"),
        ({"planned_representation_tokens": 19}, "planned representation total"),
        ({"excerpt_tokens": 19}, "exact excerpt estimate sum"),
        ({"remaining_repository_evidence_tokens": 17}, "capacity minus excerpt tokens"),
    ),
)
def test_excerpt_plan_rejects_inconsistent_accounting_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    plan = _excerpt_plan()

    with pytest.raises(ValidationError, match=message):
        RepositoryEvidenceExcerptPlan.model_validate({**plan.model_dump(), **change})


def test_excerpt_models_are_closed_frozen_and_reject_incomplete_line_evidence() -> None:
    plan = _excerpt_plan()
    excerpt = plan.excerpts[0]
    request = ExcerptRepositoryEvidenceFilesRequest(
        representation_result=plan.source_representation_plan
    )

    with pytest.raises(ValidationError):
        RepositoryEvidenceExcerptPlan.model_validate({**plan.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        ExcerptRepositoryEvidenceFilesRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError, match="include every source line exactly once"):
        type(excerpt).model_validate(
            {
                **excerpt.model_dump(),
                "line_range": {
                    "source_line_count": 1,
                    "start_line": 1,
                    "end_line": None,
                    "excerpt_line_count": 1,
                },
            }
        )
    with pytest.raises(ValidationError, match="preserve its representation and evidence"):
        type(excerpt).model_validate({**excerpt.model_dump(), "content": "rewritten"})
    with pytest.raises(ValidationError):
        plan.excerpt_tokens = 19
    with pytest.raises(ValidationError):
        request.representation_result = plan.source_representation_plan


def _serialized_section(
    estimates: tuple[int, ...] = (20, 19),
    content: str | None = None,
) -> SerializedRepositoryEvidenceSection:
    excerpt_plan = _excerpt_plan(estimates, content)
    result = DeterministicRepositoryEvidenceSerializer().serialize(
        SerializeRepositoryEvidenceRequest(excerpt_result=excerpt_plan)
    )
    assert isinstance(result, SerializedRepositoryEvidenceSection)
    return result


def _serialized_section_with_warning() -> SerializedRepositoryEvidenceSection:
    artifacts = (
        _artifact("artifact-a", "src/customer-a.component.ts"),
        _artifact(
            "artifact-demo",
            "src/demo/customer-demo.component.ts",
            role="demo",
            quality="forbidden",
        ),
        _artifact(
            "artifact-mock",
            "src/mocks/customer.mock.ts",
            role="mock",
            quality="forbidden",
        ),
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
    estimated = DeterministicRepositoryContextInputTokenEstimator(_Estimator((20, 19))).estimate(
        EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
    )
    assert isinstance(estimated, EstimatedRepositoryContextInputs)
    handoff = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
        HandoffRepositoryEvidenceSectionBudgetRequest(
            section_budget_allocation=_allocation(),
            estimated_inputs=estimated,
        )
    )
    representation = DeterministicRepositoryEvidenceRepresentationPlanner().plan(
        PlanRepositoryEvidenceRepresentationsRequest(handoff=handoff)
    )
    excerpt = DeterministicRepositoryEvidenceFileExcerpter().excerpt(
        ExcerptRepositoryEvidenceFilesRequest(representation_result=representation)
    )
    result = DeterministicRepositoryEvidenceSerializer().serialize(
        SerializeRepositoryEvidenceRequest(excerpt_result=excerpt)
    )
    assert isinstance(result, SerializedRepositoryEvidenceSection)
    return result


def test_serializer_preserves_the_complete_excerpt_plan_and_section_evidence() -> None:
    section = _serialized_section()
    excerpt_plan = section.source_excerpt_plan
    excerpt = excerpt_plan.excerpts[0]

    assert section.serializer_identity is CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1
    assert section.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
    assert section.estimator_identity == excerpt_plan.estimator_identity
    assert section.maximum_tokens == 113
    assert section.maximum_context_tokens == 101
    assert section.repository_evidence_capacity_tokens == 38
    assert section.planned_representation_tokens == 20
    assert section.excerpt_tokens == 20
    assert section.serialized_tokens == 20
    assert section.remaining_repository_evidence_tokens == 18
    assert len(section.items) == 1
    item = section.items[0]
    assert item.source_excerpt is excerpt
    assert item.candidate_identity == excerpt.candidate_identity
    assert item.path == excerpt.provenance.path
    assert item.inclusion_reason is excerpt.inclusion_reason
    assert item.lexical_rank == excerpt.lexical_rank
    assert item.input_order == excerpt.input_order
    assert item.representation_order == excerpt.representation_order
    assert item.excerpt_order == excerpt.excerpt_order
    assert item.section_order == 1
    assert item.line_range is excerpt.line_range
    assert item.content == excerpt.content
    assert item.estimator_identity == excerpt.estimator_identity
    assert item.estimated_tokens == excerpt.estimated_tokens


def test_serializer_preserves_empty_sections_and_existing_failures() -> None:
    empty_section = _serialized_section((39, 1))
    assert empty_section.items == ()
    assert empty_section.serialized_tokens == 0
    assert empty_section.remaining_repository_evidence_tokens == 38

    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=" Modify customer component",
            artifacts=(),
        )
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    result = DeterministicRepositoryEvidenceSerializer().serialize(
        SerializeRepositoryEvidenceRequest(excerpt_result=failure)
    )
    assert result is failure


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {
                "serializer_identity": {
                    "name": "canonical_repository_evidence_section",
                    "version": 2,
                }
            },
            "supported serializer identity",
        ),
        ({"section": "task"}, "repository-evidence identity"),
        ({"maximum_tokens": 114}, "full model window"),
        ({"maximum_context_tokens": 100}, "total context maximum"),
        ({"repository_evidence_capacity_tokens": 37}, "repository-evidence capacity"),
        ({"planned_representation_tokens": 19}, "planned representation total"),
        ({"excerpt_tokens": 19}, "excerpt total"),
        ({"serialized_tokens": 19}, "exact section item estimate sum"),
        ({"remaining_repository_evidence_tokens": 17}, "capacity minus serialized tokens"),
    ),
)
def test_serializer_rejects_inconsistent_section_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    section = _serialized_section()

    with pytest.raises(ValidationError, match=message):
        SerializedRepositoryEvidenceSection.model_validate({**section.model_dump(), **change})


def test_serializer_models_reject_incomplete_reordered_and_rewritten_evidence() -> None:
    section = _serialized_section((20, 18))
    item = section.items[0]
    request = SerializeRepositoryEvidenceRequest(excerpt_result=section.source_excerpt_plan)

    with pytest.raises(ValidationError, match="every excerpt in canonical order"):
        SerializedRepositoryEvidenceSection.model_validate(
            {**section.model_dump(), "items": section.model_dump()["items"][:1]}
        )
    with pytest.raises(ValidationError, match="every excerpt in canonical order"):
        SerializedRepositoryEvidenceSection.model_validate(
            {**section.model_dump(), "items": tuple(reversed(section.model_dump()["items"]))}
        )
    with pytest.raises(ValidationError, match="preserve its excerpt unchanged"):
        type(item).model_validate({**item.model_dump(), "content": "rewritten"})
    with pytest.raises(ValidationError):
        SerializedRepositoryEvidenceSection.model_validate(
            {**section.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        SerializeRepositoryEvidenceRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        section.serialized_tokens = 19
    with pytest.raises(ValidationError):
        request.excerpt_result = section.source_excerpt_plan


def test_warnings_planner_projects_only_preserved_hard_filter_exclusions() -> None:
    section = _serialized_section_with_warning()
    handoff = section.source_excerpt_plan.source_representation_plan.source_handoff
    source_selection = handoff.repository_context_input_result
    assert isinstance(source_selection, RepositoryContextInputBudgetSelection)

    result = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(repository_evidence_result=section)
    )

    assert isinstance(result, RepositoryWarningsSectionPlan)
    assert result.source_repository_evidence_section is section
    assert result.planner_identity is HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1
    assert result.section is ContextSectionIdentity.WARNINGS
    assert len(result.warnings) == 2
    warning = result.warnings[0]
    exclusion = source_selection.excluded_candidates[0]
    candidate = exclusion.decision.score_decision.filter_decision.candidate
    assert warning.source_exclusion is exclusion
    assert warning.candidate_identity == candidate.identity
    assert warning.provenance == candidate.provenance
    assert warning.path == candidate.provenance.path
    assert warning.exclusion_reasons == (exclusion.decision.score_decision.filter_decision.reasons)
    assert warning.evidence_order == 1
    assert warning.warning_order == 1
    assert [item.warning_order for item in result.warnings] == [1, 2]
    assert [item.candidate_identity for item in source_selection.budget_exclusions] == [
        source_selection.estimated_inputs[1].candidate_identity
    ]


def test_warnings_planner_preserves_empty_plans_and_existing_failures() -> None:
    empty = _serialized_section()
    result = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(repository_evidence_result=empty)
    )
    assert isinstance(result, RepositoryWarningsSectionPlan)
    assert result.warnings == ()

    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=" Modify customer component",
            artifacts=(),
        )
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    failure_result = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(repository_evidence_result=failure)
    )
    assert failure_result is failure


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {"planner_identity": {"name": "hard_filter_repository_warnings", "version": 2}},
            "supported planner identity",
        ),
        ({"section": "repository_evidence"}, "warnings section identity"),
        ({"warnings": ()}, "every hard-filter exclusion"),
    ),
)
def test_warnings_plan_rejects_missing_or_inconsistent_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    section = _serialized_section_with_warning()
    result = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(repository_evidence_result=section)
    )
    assert isinstance(result, RepositoryWarningsSectionPlan)

    with pytest.raises(ValidationError, match=message):
        RepositoryWarningsSectionPlan.model_validate({**result.model_dump(), **change})

    if "warnings" not in change:
        with pytest.raises(ValidationError, match="existing evidence order"):
            RepositoryWarningsSectionPlan.model_validate(
                {
                    **result.model_dump(),
                    "warnings": tuple(reversed(result.model_dump()["warnings"])),
                }
            )


def test_warning_models_reject_rewritten_invented_and_mutable_evidence() -> None:
    result = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(
            repository_evidence_result=_serialized_section_with_warning()
        )
    )
    assert isinstance(result, RepositoryWarningsSectionPlan)
    warning = result.warnings[0]
    request = PlanRepositoryWarningsSectionRequest(
        repository_evidence_result=result.source_repository_evidence_section
    )

    with pytest.raises(ValidationError, match="preserve its hard-filter exclusion unchanged"):
        PlannedRepositoryWarning.model_validate({**warning.model_dump(), "path": "src/invented.ts"})
    with pytest.raises(ValidationError, match="preserve its hard-filter exclusion unchanged"):
        PlannedRepositoryWarning.model_validate({**warning.model_dump(), "warning_order": 2})
    with pytest.raises(ValidationError):
        PlannedRepositoryWarning.model_validate({**warning.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        PlanRepositoryWarningsSectionRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        warning.path = "src/rewritten.ts"
    with pytest.raises(ValidationError):
        request.repository_evidence_result = result.source_repository_evidence_section


def _serialized_warnings_section() -> SerializedRepositoryWarningsSection:
    plan = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(
            repository_evidence_result=_serialized_section_with_warning()
        )
    )
    result = DeterministicRepositoryWarningsSerializer().serialize(
        SerializeRepositoryWarningsRequest(warnings_result=plan)
    )
    assert isinstance(result, SerializedRepositoryWarningsSection)
    return result


def test_warnings_serializer_preserves_the_complete_plan_and_warning_evidence() -> None:
    section = _serialized_warnings_section()
    plan = section.source_warnings_plan
    warning = plan.warnings[0]

    assert section.serializer_identity is CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1
    assert section.section is ContextSectionIdentity.WARNINGS
    assert len(section.items) == 2
    item = section.items[0]
    assert item.source_warning is warning
    assert item.candidate_identity == warning.candidate_identity
    assert item.provenance == warning.provenance
    assert item.path == warning.path
    assert item.exclusion_reasons == warning.exclusion_reasons
    assert item.evidence_order == warning.evidence_order
    assert item.warning_order == warning.warning_order
    assert item.section_order == 1
    assert [candidate.candidate_identity for candidate in section.items] == [
        candidate.candidate_identity for candidate in plan.warnings
    ]
    excerpt_plan = plan.source_repository_evidence_section.source_excerpt_plan
    handoff = excerpt_plan.source_representation_plan.source_handoff
    selection = handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert [item.candidate_identity for item in selection.budget_exclusions] == [
        selection.estimated_inputs[1].candidate_identity
    ]


def test_warnings_serializer_preserves_empty_sections_and_existing_failures() -> None:
    empty_plan = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(repository_evidence_result=_serialized_section())
    )
    result = DeterministicRepositoryWarningsSerializer().serialize(
        SerializeRepositoryWarningsRequest(warnings_result=empty_plan)
    )
    assert isinstance(result, SerializedRepositoryWarningsSection)
    assert result.items == ()

    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text=" Modify customer component",
            artifacts=(),
        )
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    failure_result = DeterministicRepositoryWarningsSerializer().serialize(
        SerializeRepositoryWarningsRequest(warnings_result=failure)
    )
    assert failure_result is failure


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {
                "serializer_identity": {
                    "name": "canonical_repository_warnings_section",
                    "version": 2,
                }
            },
            "supported serializer identity",
        ),
        ({"section": "repository_evidence"}, "warnings identity"),
        ({"items": ()}, "every planned warning"),
    ),
)
def test_warnings_serializer_rejects_missing_or_inconsistent_evidence(
    change: dict[str, object],
    message: str,
) -> None:
    section = _serialized_warnings_section()

    with pytest.raises(ValidationError, match=message):
        SerializedRepositoryWarningsSection.model_validate({**section.model_dump(), **change})

    if "items" not in change:
        with pytest.raises(ValidationError, match="warning order"):
            SerializedRepositoryWarningsSection.model_validate(
                {
                    **section.model_dump(),
                    "items": tuple(reversed(section.model_dump()["items"])),
                }
            )


def test_warnings_serializer_models_reject_rewritten_invented_and_mutable_evidence() -> None:
    section = _serialized_warnings_section()
    item = section.items[0]
    request = SerializeRepositoryWarningsRequest(warnings_result=section.source_warnings_plan)

    with pytest.raises(ValidationError, match="preserve its planned warning unchanged"):
        SerializedRepositoryWarningItem.model_validate(
            {**item.model_dump(), "path": "src/invented.ts"}
        )
    with pytest.raises(ValidationError, match="preserve its planned warning unchanged"):
        SerializedRepositoryWarningItem.model_validate({**item.model_dump(), "section_order": 2})
    with pytest.raises(ValidationError):
        SerializedRepositoryWarningItem.model_validate({**item.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        SerializeRepositoryWarningsRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        item.path = "src/rewritten.ts"
    with pytest.raises(ValidationError):
        request.warnings_result = section.source_warnings_plan


def _output_contract_plan() -> OutputContractSectionPlan:
    result = DeterministicOutputContractSectionPlanner().plan(
        PlanOutputContractSectionRequest(repository_warnings_result=_serialized_warnings_section())
    )
    assert isinstance(result, OutputContractSectionPlan)
    return result


def test_output_contract_planner_preserves_source_and_separates_canonical_directives() -> None:
    source = _serialized_warnings_section()
    result = DeterministicOutputContractSectionPlanner().plan(
        PlanOutputContractSectionRequest(repository_warnings_result=source)
    )

    assert isinstance(result, OutputContractSectionPlan)
    assert result.source_repository_warnings_section is source
    assert result.planner_identity is CONTEXT_ONLY_OUTPUT_CONTRACT_PLANNER_V1
    assert result.section is ContextSectionIdentity.OUTPUT_CONTRACT
    assert [item.identity for item in result.required_response_elements] == [
        RequiredResponseElementIdentity.CONCISE_TASK_INTERPRETATION,
        RequiredResponseElementIdentity.FILES_THAT_SHOULD_CHANGE,
        RequiredResponseElementIdentity.IMPLEMENTATION_PLAN,
        RequiredResponseElementIdentity.RISKS_AND_UNKNOWNS,
    ]
    assert [item.directive_order for item in result.required_response_elements] == [1, 2, 3, 4]
    assert [item.identity for item in result.prohibitions] == [
        OutputProhibitionIdentity.WRITE_CODE,
        OutputProhibitionIdentity.CALL_TOOLS_NOT_LISTED_BY_RUNTIME,
    ]
    assert [item.directive_order for item in result.prohibitions] == [1, 2]
    evidence_section = source.source_warnings_plan.source_repository_evidence_section
    representation_plan = evidence_section.source_excerpt_plan.source_representation_plan
    selection = representation_plan.source_handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert [item.candidate_identity for item in selection.budget_exclusions] == [
        selection.estimated_inputs[1].candidate_identity
    ]


def test_output_contract_planner_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicOutputContractSectionPlanner().plan(
        PlanOutputContractSectionRequest(repository_warnings_result=failure)
    )

    assert result is failure


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {"planner_identity": {"name": "context_only_output_contract", "version": 2}},
            "supported planner identity",
        ),
        ({"section": "warnings"}, "output-contract section identity"),
        ({"required_response_elements": ()}, "every required response element"),
        ({"prohibitions": ()}, "every prohibition"),
    ),
)
def test_output_contract_plan_rejects_missing_or_inconsistent_directives(
    change: dict[str, object],
    message: str,
) -> None:
    plan = _output_contract_plan()

    with pytest.raises(ValidationError, match=message):
        OutputContractSectionPlan.model_validate({**plan.model_dump(), **change})


def test_output_contract_models_reject_reordered_rewritten_invented_and_mutable_data() -> None:
    plan = _output_contract_plan()
    requirement = plan.required_response_elements[0]
    prohibition = plan.prohibitions[0]
    request = PlanOutputContractSectionRequest(
        repository_warnings_result=plan.source_repository_warnings_section
    )

    with pytest.raises(ValidationError, match="canonical directive order"):
        RequiredResponseElementDirective.model_validate(
            {**requirement.model_dump(), "directive_order": 2}
        )
    with pytest.raises(ValidationError, match="canonical directive order"):
        OutputProhibitionDirective.model_validate(
            {**prohibition.model_dump(), "directive_order": 2}
        )
    with pytest.raises(ValidationError):
        RequiredResponseElementDirective.model_validate(
            {**requirement.model_dump(), "identity": "invented_requirement"}
        )
    with pytest.raises(ValidationError):
        OutputProhibitionDirective.model_validate(
            {**prohibition.model_dump(), "identity": "invented_prohibition"}
        )
    with pytest.raises(ValidationError, match="canonical order"):
        OutputContractSectionPlan.model_validate(
            {
                **plan.model_dump(),
                "required_response_elements": tuple(
                    reversed(plan.model_dump()["required_response_elements"])
                ),
            }
        )
    with pytest.raises(ValidationError, match="canonical order"):
        OutputContractSectionPlan.model_validate(
            {
                **plan.model_dump(),
                "prohibitions": (plan.model_dump()["prohibitions"][0],) * 2,
            }
        )
    with pytest.raises(ValidationError):
        OutputContractSectionPlan.model_validate({**plan.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        PlanOutputContractSectionRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        requirement.directive_order = 2
    with pytest.raises(ValidationError):
        request.repository_warnings_result = plan.source_repository_warnings_section


def _serialized_output_contract() -> SerializedOutputContractSection:
    result = DeterministicOutputContractSerializer().serialize(
        SerializeOutputContractRequest(output_contract_result=_output_contract_plan())
    )
    assert isinstance(result, SerializedOutputContractSection)
    return result


def test_output_contract_serializer_preserves_complete_plan_and_distinct_directives() -> None:
    plan = _output_contract_plan()
    result = DeterministicOutputContractSerializer().serialize(
        SerializeOutputContractRequest(output_contract_result=plan)
    )

    assert isinstance(result, SerializedOutputContractSection)
    assert result.source_output_contract_plan is plan
    assert result.serializer_identity is CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1
    assert result.section is ContextSectionIdentity.OUTPUT_CONTRACT
    assert tuple(item.source_directive for item in result.required_response_elements) == (
        plan.required_response_elements
    )
    assert tuple(item.source_directive for item in result.prohibitions) == plan.prohibitions
    assert [item.identity for item in result.required_response_elements] == [
        RequiredResponseElementIdentity.CONCISE_TASK_INTERPRETATION,
        RequiredResponseElementIdentity.FILES_THAT_SHOULD_CHANGE,
        RequiredResponseElementIdentity.IMPLEMENTATION_PLAN,
        RequiredResponseElementIdentity.RISKS_AND_UNKNOWNS,
    ]
    assert [item.section_order for item in result.required_response_elements] == [1, 2, 3, 4]
    assert [item.identity for item in result.prohibitions] == [
        OutputProhibitionIdentity.WRITE_CODE,
        OutputProhibitionIdentity.CALL_TOOLS_NOT_LISTED_BY_RUNTIME,
    ]
    assert [item.section_order for item in result.prohibitions] == [1, 2]

    warnings = plan.source_repository_warnings_section
    evidence = warnings.source_warnings_plan.source_repository_evidence_section
    handoff = evidence.source_excerpt_plan.source_representation_plan.source_handoff
    selection = handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert result.source_output_contract_plan.source_repository_warnings_section is warnings
    assert [item.candidate_identity for item in selection.budget_exclusions] == [
        selection.estimated_inputs[1].candidate_identity
    ]


def test_output_contract_serializer_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicOutputContractSerializer().serialize(
        SerializeOutputContractRequest(output_contract_result=failure)
    )

    assert result is failure


@pytest.mark.parametrize(
    ("change", "message"),
    (
        (
            {
                "serializer_identity": {
                    "name": "canonical_output_contract_section",
                    "version": 2,
                }
            },
            "supported serializer identity",
        ),
        ({"section": "warnings"}, "output-contract identity"),
        ({"required_response_elements": ()}, "every directive"),
        ({"prohibitions": ()}, "every directive"),
    ),
)
def test_output_contract_serializer_rejects_missing_or_inconsistent_directives(
    change: dict[str, object],
    message: str,
) -> None:
    section = _serialized_output_contract()

    with pytest.raises(ValidationError, match=message):
        SerializedOutputContractSection.model_validate({**section.model_dump(), **change})


def test_serialized_output_contract_models_reject_rewritten_invented_and_mutable_data() -> None:
    section = _serialized_output_contract()
    requirement = section.required_response_elements[0]
    prohibition = section.prohibitions[0]
    request = SerializeOutputContractRequest(
        output_contract_result=section.source_output_contract_plan
    )

    with pytest.raises(ValidationError, match="preserve its directive unchanged"):
        SerializedRequiredResponseElementDirective.model_validate(
            {**requirement.model_dump(), "section_order": 2}
        )
    with pytest.raises(ValidationError, match="preserve its directive unchanged"):
        SerializedOutputProhibitionDirective.model_validate(
            {**prohibition.model_dump(), "directive_order": 2}
        )
    with pytest.raises(ValidationError):
        SerializedRequiredResponseElementDirective.model_validate(
            {**requirement.model_dump(), "identity": "invented_requirement"}
        )
    with pytest.raises(ValidationError):
        SerializedOutputProhibitionDirective.model_validate(
            {**prohibition.model_dump(), "identity": "invented_prohibition"}
        )
    with pytest.raises(ValidationError, match="canonical order"):
        SerializedOutputContractSection.model_validate(
            {
                **section.model_dump(),
                "required_response_elements": tuple(
                    reversed(section.model_dump()["required_response_elements"])
                ),
            }
        )
    with pytest.raises(ValidationError, match="canonical order"):
        SerializedOutputContractSection.model_validate(
            {
                **section.model_dump(),
                "prohibitions": (section.model_dump()["prohibitions"][0],) * 2,
            }
        )
    with pytest.raises(ValidationError):
        SerializedOutputContractSection.model_validate(
            {**section.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        SerializeOutputContractRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        requirement.section_order = 2
    with pytest.raises(ValidationError):
        request.output_contract_result = section.source_output_contract_plan


def test_context_serializer_preserves_the_complete_output_contract_section() -> None:
    source = _serialized_output_contract()

    result = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=source)
    )

    assert isinstance(result, SerializedContext)
    assert result.serializer_identity is CANONICAL_CONTEXT_SERIALIZER_V1
    assert result.output_contract_section is source
    warnings = source.source_output_contract_plan.source_repository_warnings_section
    evidence = warnings.source_warnings_plan.source_repository_evidence_section
    handoff = evidence.source_excerpt_plan.source_representation_plan.source_handoff
    selection = handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert [item.candidate_identity for item in selection.budget_exclusions] == [
        selection.estimated_inputs[1].candidate_identity
    ]


def test_context_serializer_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=failure)
    )

    assert result is failure


def test_context_serialization_models_are_closed_versioned_and_immutable() -> None:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)
    request = SerializeContextRequest(output_contract_result=context.output_contract_section)

    with pytest.raises(ValidationError, match="supported serializer identity"):
        SerializedContext.model_validate(
            {
                **context.model_dump(),
                "serializer_identity": {"name": "canonical_context", "version": 2},
            }
        )
    with pytest.raises(ValidationError):
        SerializedContext.model_validate({**context.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        SerializeContextRequest.model_validate({**request.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        context.output_contract_section = _serialized_output_contract()
    with pytest.raises(ValidationError):
        request.output_contract_result = context.output_contract_section


def _context_task_section_plan() -> ContextTaskSectionPlan:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)
    result = DeterministicContextTaskSectionPlanner().plan(
        PlanContextTaskSectionRequest(
            context_result=context,
            task_text="Modify customer component",
        )
    )
    assert isinstance(result, ContextTaskSectionPlan)
    return result


def test_context_task_section_planner_preserves_context_text_and_classification() -> None:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)
    classification = serialized_context_task_classification(context)

    result = DeterministicContextTaskSectionPlanner().plan(
        PlanContextTaskSectionRequest(
            context_result=context,
            task_text="Modify customer component",
        )
    )

    assert isinstance(result, ContextTaskSectionPlan)
    assert result.source_context is context
    assert result.planner_identity is CONTEXT_TASK_SECTION_PLANNER_V1
    assert result.section is ContextSectionIdentity.TASK
    assert result.task_text == "Modify customer component"
    assert result.classification is classification


def test_context_task_section_planner_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicContextTaskSectionPlanner().plan(
        PlanContextTaskSectionRequest(context_result=failure, task_text=" invalid")
    )

    assert result is failure


def test_context_task_section_plan_is_closed_versioned_and_immutable() -> None:
    plan = _context_task_section_plan()
    request = PlanContextTaskSectionRequest(
        context_result=plan.source_context,
        task_text=plan.task_text,
    )

    with pytest.raises(ValidationError, match="supported planner identity"):
        ContextTaskSectionPlan.model_validate(
            {
                **plan.model_dump(),
                "planner_identity": {"name": "context_task_section", "version": 2},
            }
        )
    with pytest.raises(ValidationError, match="task section identity"):
        ContextTaskSectionPlan.model_validate({**plan.model_dump(), "section": "patterns"})
    with pytest.raises(ValidationError, match="preserve the existing classification"):
        ContextTaskSectionPlan.model_validate(
            {
                **plan.model_dump(),
                "classification": {**plan.classification.model_dump(), "stack": "spring"},
            }
        )
    with pytest.raises(ValidationError, match="surrounding whitespace"):
        ContextTaskSectionPlan.model_validate({**plan.model_dump(), "task_text": " invalid"})
    with pytest.raises(ValidationError):
        ContextTaskSectionPlan.model_validate({**plan.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        PlanContextTaskSectionRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        plan.task_text = "Rewrite customer component"
    with pytest.raises(ValidationError):
        request.task_text = "Rewrite customer component"


def test_context_task_section_serializer_preserves_the_complete_plan() -> None:
    plan = _context_task_section_plan()

    result = DeterministicContextTaskSectionSerializer().serialize(
        SerializeContextTaskSectionRequest(task_section_result=plan)
    )

    assert isinstance(result, SerializedContextTaskSection)
    assert result.source_task_section_plan is plan
    assert result.serializer_identity is CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1
    assert result.section is ContextSectionIdentity.TASK
    assert result.task_text == plan.task_text
    assert result.classification is plan.classification
    assert result.source_task_section_plan.source_context is plan.source_context


def test_context_task_section_serializer_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicContextTaskSectionSerializer().serialize(
        SerializeContextTaskSectionRequest(task_section_result=failure)
    )

    assert result is failure


def test_serialized_context_task_section_is_closed_versioned_and_immutable() -> None:
    plan = _context_task_section_plan()
    section = DeterministicContextTaskSectionSerializer().serialize(
        SerializeContextTaskSectionRequest(task_section_result=plan)
    )
    assert isinstance(section, SerializedContextTaskSection)
    request = SerializeContextTaskSectionRequest(task_section_result=plan)

    with pytest.raises(ValidationError, match="supported serializer identity"):
        SerializedContextTaskSection.model_validate(
            {
                **section.model_dump(),
                "serializer_identity": {
                    "name": "canonical_context_task_section",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="task section identity"):
        SerializedContextTaskSection.model_validate({**section.model_dump(), "section": "patterns"})
    with pytest.raises(ValidationError, match="preserve its plan unchanged"):
        SerializedContextTaskSection.model_validate(
            {**section.model_dump(), "task_text": "Rewrite customer component"}
        )
    with pytest.raises(ValidationError):
        SerializedContextTaskSection.model_validate({**section.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        SerializeContextTaskSectionRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        section.task_text = "Rewrite customer component"
    with pytest.raises(ValidationError):
        request.task_section_result = plan


def test_context_explainer_preserves_the_complete_serialized_context() -> None:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)

    result = DeterministicContextExplainer().explain(ExplainContextRequest(context_result=context))

    assert isinstance(result, ContextExplanation)
    assert result.explainer_identity is CANONICAL_CONTEXT_EXPLAINER_V1
    assert result.source_context is context
    output_contract_plan = context.output_contract_section.source_output_contract_plan
    warnings = output_contract_plan.source_repository_warnings_section
    evidence = warnings.source_warnings_plan.source_repository_evidence_section
    representation_plan = evidence.source_excerpt_plan.source_representation_plan
    selection = representation_plan.source_handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert [item.candidate_identity for item in selection.budget_exclusions] == [
        selection.estimated_inputs[1].candidate_identity
    ]


def test_context_explainer_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicContextExplainer().explain(ExplainContextRequest(context_result=failure))

    assert result is failure


def test_context_explanation_models_are_closed_versioned_and_immutable() -> None:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)
    explanation = DeterministicContextExplainer().explain(
        ExplainContextRequest(context_result=context)
    )
    assert isinstance(explanation, ContextExplanation)
    request = ExplainContextRequest(context_result=context)

    with pytest.raises(ValidationError, match="supported explainer identity"):
        ContextExplanation.model_validate(
            {
                **explanation.model_dump(),
                "explainer_identity": {
                    "name": "canonical_context_explanation",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError):
        ContextExplanation.model_validate({**explanation.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        ExplainContextRequest.model_validate({**request.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        explanation.source_context = context
    with pytest.raises(ValidationError):
        request.context_result = context


def test_stored_context_packet_builder_preserves_complete_context_explanation() -> None:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)
    explanation = DeterministicContextExplainer().explain(
        ExplainContextRequest(context_result=context)
    )
    assert isinstance(explanation, ContextExplanation)

    result = DeterministicStoredContextPacketBuilder().build(
        BuildStoredContextPacketRequest(explanation_result=explanation)
    )

    assert isinstance(result, StoredContextPacket)
    assert result.contract_identity is CANONICAL_STORED_CONTEXT_PACKET_V1
    assert result.source_explanation is explanation
    output_contract_plan = context.output_contract_section.source_output_contract_plan
    warnings = output_contract_plan.source_repository_warnings_section
    evidence = warnings.source_warnings_plan.source_repository_evidence_section
    handoff = evidence.source_excerpt_plan.source_representation_plan.source_handoff
    selection = handoff.repository_context_input_result
    assert isinstance(selection, RepositoryContextInputBudgetSelection)
    assert [item.candidate_identity for item in selection.budget_exclusions] == [
        selection.estimated_inputs[1].candidate_identity
    ]


def test_stored_context_packet_builder_preserves_existing_failures() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" Modify customer component", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)

    result = DeterministicStoredContextPacketBuilder().build(
        BuildStoredContextPacketRequest(explanation_result=failure)
    )

    assert result is failure


def test_stored_context_packet_models_are_closed_versioned_and_immutable() -> None:
    context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=_serialized_output_contract())
    )
    assert isinstance(context, SerializedContext)
    explanation = DeterministicContextExplainer().explain(
        ExplainContextRequest(context_result=context)
    )
    assert isinstance(explanation, ContextExplanation)
    packet = DeterministicStoredContextPacketBuilder().build(
        BuildStoredContextPacketRequest(explanation_result=explanation)
    )
    assert isinstance(packet, StoredContextPacket)
    request = BuildStoredContextPacketRequest(explanation_result=explanation)

    with pytest.raises(ValidationError, match="supported contract identity"):
        StoredContextPacket.model_validate(
            {
                **packet.model_dump(),
                "contract_identity": {
                    "name": "canonical_stored_context_packet",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError):
        StoredContextPacket.model_validate({**packet.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        BuildStoredContextPacketRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        packet.source_explanation = explanation
    with pytest.raises(ValidationError):
        request.explanation_result = explanation
