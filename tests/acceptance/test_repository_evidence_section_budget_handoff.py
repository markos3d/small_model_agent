import json
from pathlib import Path

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.patterns.yaml_source import YamlPatternSource
from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.aggregate_context_sections import (
    AggregateContextSectionsRequest,
    DeterministicContextSectionsAggregator,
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
from smc.application.plan_context_approved_patterns_section import (
    DeterministicContextApprovedPatternsSectionPlanner,
    PlanContextApprovedPatternsSectionRequest,
)
from smc.application.plan_context_architecture_constraints_section import (
    DeterministicContextArchitectureConstraintsSectionPlanner,
    PlanContextArchitectureConstraintsSectionRequest,
)
from smc.application.plan_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionPlanner,
    PlanContextMandatoryRulesSectionRequest,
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
from smc.application.serialize_context_approved_patterns_section import (
    DeterministicContextApprovedPatternsSectionSerializer,
    SerializeContextApprovedPatternsSectionRequest,
)
from smc.application.serialize_context_architecture_constraints_section import (
    DeterministicContextArchitectureConstraintsSectionSerializer,
    SerializeContextArchitectureConstraintsSectionRequest,
)
from smc.application.serialize_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionSerializer,
    SerializeContextMandatoryRulesSectionRequest,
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
from smc.domain.context_architecture import (
    ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
    CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_explanation import (
    CANONICAL_CONTEXT_EXPLAINER_V1,
    ContextExplanation,
)
from smc.domain.context_input import (
    EstimatedRepositoryContextInputs,
    LoadedRepositoryContextInputs,
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputPlan,
)
from smc.domain.context_mandatory_rules import (
    CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1,
    MANDATORY_RULES_SECTION_PLANNER_V1,
    MandatoryRulesSectionPlan,
    SerializedMandatoryRulesSection,
)
from smc.domain.context_patterns import (
    APPROVED_PATTERNS_SECTION_PLANNER_V1,
    CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1,
    ApprovedPatternsSectionPlan,
    ProjectStackVersion,
    SerializedApprovedPatternsSection,
)
from smc.domain.context_sections import (
    CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
    AggregatedContextSections,
)
from smc.domain.context_task import (
    CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
    CONTEXT_TASK_SECTION_PLANNER_V1,
    ContextTaskSectionPlan,
    SerializedContextTaskSection,
    serialized_context_task_classification,
)
from smc.domain.knowledge import KnowledgeItem
from smc.domain.output_contract import (
    CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1,
    OutputContractSectionPlan,
    SerializedOutputContractSection,
)
from smc.domain.repository_evidence import (
    ADMITTED_FULL_FILE_LINE_EXCERPTER_V1,
    ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1,
    CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1,
    CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1,
    HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1,
    RepositoryEvidenceExcerptPlan,
    RepositoryEvidenceRepresentationPlan,
    RepositoryWarningsSectionPlan,
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningsSection,
)
from smc.domain.stored_context_packet import (
    CANONICAL_STORED_CONTEXT_PACKET_V1,
    StoredContextPacket,
)

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
EXPECTED = EXPECTED_ROOT / "phase4-repository-evidence-section-budget-handoff-v1.json"
REPRESENTATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-repository-evidence-representation-planning-v1.json"
)
EXCERPT_EXPECTED = EXPECTED_ROOT / "phase4-repository-evidence-file-excerpting-v1.json"
SERIALIZATION_EXPECTED = EXPECTED_ROOT / "phase4-repository-evidence-section-serialization-v1.json"
WARNINGS_EXPECTED = EXPECTED_ROOT / "phase4-repository-warnings-section-planning-v1.json"
WARNINGS_SERIALIZATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-repository-warnings-section-serialization-v1.json"
)
OUTPUT_CONTRACT_EXPECTED = EXPECTED_ROOT / "phase4-output-contract-section-planning-v1.json"
OUTPUT_CONTRACT_SERIALIZATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-output-contract-section-serialization-v1.json"
)
CONTEXT_SERIALIZATION_EXPECTED = EXPECTED_ROOT / "phase4-context-serialization-v1.json"
TASK_SECTION_EXPECTED = EXPECTED_ROOT / "phase4-context-task-section-planning-v1.json"
TASK_SECTION_SERIALIZATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-context-task-section-serialization-v1.json"
)
MANDATORY_RULES_EXPECTED = EXPECTED_ROOT / "phase4-context-mandatory-rules-section-planning-v1.json"
MANDATORY_RULES_SERIALIZATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-context-mandatory-rules-section-serialization-v1.json"
)
ARCHITECTURE_CONSTRAINTS_EXPECTED = (
    EXPECTED_ROOT / "phase4-context-architecture-constraints-section-planning-v1.json"
)
ARCHITECTURE_CONSTRAINTS_SERIALIZATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-context-architecture-constraints-section-serialization-v1.json"
)
APPROVED_PATTERNS_EXPECTED = (
    EXPECTED_ROOT / "phase4-context-approved-patterns-section-planning-v1.json"
)
APPROVED_PATTERNS_SERIALIZATION_EXPECTED = (
    EXPECTED_ROOT / "phase4-context-approved-patterns-section-serialization-v1.json"
)
CONTEXT_SECTIONS_AGGREGATION_EXPECTED = EXPECTED_ROOT / "phase4-context-section-aggregation-v1.json"
CONTEXT_EXPLANATION_EXPECTED = EXPECTED_ROOT / "phase4-context-explanation-v1.json"
STORED_CONTEXT_PACKET_EXPECTED = EXPECTED_ROOT / "phase4-stored-context-packet-v1.json"
REPOSITORY = FIXTURE_ROOT / "angular_spring_repository"
PATTERN_REPOSITORY = FIXTURE_ROOT / "pattern_repository"


def test_versioned_repository_evidence_section_budget_handoff_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    representation_expected = json.loads(REPRESENTATION_EXPECTED.read_text(encoding="utf-8"))
    excerpt_expected = json.loads(EXCERPT_EXPECTED.read_text(encoding="utf-8"))
    serialization_expected = json.loads(SERIALIZATION_EXPECTED.read_text(encoding="utf-8"))
    warnings_expected = json.loads(WARNINGS_EXPECTED.read_text(encoding="utf-8"))
    warnings_serialization_expected = json.loads(
        WARNINGS_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    output_contract_expected = json.loads(OUTPUT_CONTRACT_EXPECTED.read_text(encoding="utf-8"))
    output_contract_serialization_expected = json.loads(
        OUTPUT_CONTRACT_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    context_serialization_expected = json.loads(
        CONTEXT_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    task_section_expected = json.loads(TASK_SECTION_EXPECTED.read_text(encoding="utf-8"))
    task_section_serialization_expected = json.loads(
        TASK_SECTION_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    mandatory_rules_expected = json.loads(MANDATORY_RULES_EXPECTED.read_text(encoding="utf-8"))
    mandatory_rules_serialization_expected = json.loads(
        MANDATORY_RULES_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    architecture_constraints_expected = json.loads(
        ARCHITECTURE_CONSTRAINTS_EXPECTED.read_text(encoding="utf-8")
    )
    architecture_constraints_serialization_expected = json.loads(
        ARCHITECTURE_CONSTRAINTS_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    approved_patterns_expected = json.loads(APPROVED_PATTERNS_EXPECTED.read_text(encoding="utf-8"))
    approved_patterns_serialization_expected = json.loads(
        APPROVED_PATTERNS_SERIALIZATION_EXPECTED.read_text(encoding="utf-8")
    )
    context_sections_aggregation_expected = json.loads(
        CONTEXT_SECTIONS_AGGREGATION_EXPECTED.read_text(encoding="utf-8")
    )
    context_explanation_expected = json.loads(
        CONTEXT_EXPLANATION_EXPECTED.read_text(encoding="utf-8")
    )
    stored_context_packet_expected = json.loads(
        STORED_CONTEXT_PACKET_EXPECTED.read_text(encoding="utf-8")
    )
    assert expected["schema_version"] == 1
    assert representation_expected["schema_version"] == 1
    assert excerpt_expected["schema_version"] == 1
    assert serialization_expected["schema_version"] == 1
    assert warnings_expected["schema_version"] == 1
    assert warnings_serialization_expected["schema_version"] == 1
    assert output_contract_expected["schema_version"] == 1
    assert output_contract_serialization_expected["schema_version"] == 1
    assert context_serialization_expected["schema_version"] == 1
    assert task_section_expected["schema_version"] == 1
    assert task_section_serialization_expected["schema_version"] == 1
    assert mandatory_rules_expected["schema_version"] == 1
    assert mandatory_rules_serialization_expected["schema_version"] == 1
    assert architecture_constraints_expected["schema_version"] == 1
    assert architecture_constraints_serialization_expected["schema_version"] == 1
    assert approved_patterns_expected["schema_version"] == 1
    assert approved_patterns_serialization_expected["schema_version"] == 1
    assert context_sections_aggregation_expected["schema_version"] == 1
    assert context_explanation_expected["schema_version"] == 1
    assert stored_context_packet_expected["schema_version"] == 1
    assert representation_expected["source_fixture"] == EXPECTED.name
    assert excerpt_expected["source_fixture"] == REPRESENTATION_EXPECTED.name
    assert serialization_expected["source_fixture"] == EXCERPT_EXPECTED.name
    assert warnings_expected["source_fixture"] == SERIALIZATION_EXPECTED.name
    assert warnings_serialization_expected["source_fixture"] == WARNINGS_EXPECTED.name
    assert output_contract_expected["source_fixture"] == WARNINGS_SERIALIZATION_EXPECTED.name
    assert output_contract_serialization_expected["source_fixture"] == OUTPUT_CONTRACT_EXPECTED.name
    assert context_serialization_expected["source_fixture"] == (
        OUTPUT_CONTRACT_SERIALIZATION_EXPECTED.name
    )
    assert task_section_expected["source_fixture"] == CONTEXT_SERIALIZATION_EXPECTED.name
    assert task_section_serialization_expected["source_fixture"] == TASK_SECTION_EXPECTED.name
    assert mandatory_rules_expected["source_fixture"] == TASK_SECTION_SERIALIZATION_EXPECTED.name
    assert mandatory_rules_serialization_expected["source_fixture"] == MANDATORY_RULES_EXPECTED.name
    assert architecture_constraints_expected["source_fixture"] == (
        MANDATORY_RULES_SERIALIZATION_EXPECTED.name
    )
    assert architecture_constraints_serialization_expected["source_fixture"] == (
        ARCHITECTURE_CONSTRAINTS_EXPECTED.name
    )
    assert approved_patterns_expected["source_fixture"] == (
        ARCHITECTURE_CONSTRAINTS_SERIALIZATION_EXPECTED.name
    )
    assert approved_patterns_serialization_expected["source_fixture"] == (
        APPROVED_PATTERNS_EXPECTED.name
    )
    assert context_sections_aggregation_expected["source_fixture"] == (
        APPROVED_PATTERNS_SERIALIZATION_EXPECTED.name
    )
    assert context_explanation_expected["source_fixture"] == CONTEXT_SERIALIZATION_EXPECTED.name
    assert stored_context_packet_expected["source_fixture"] == CONTEXT_EXPLANATION_EXPECTED.name
    assert stored_context_packet_expected["stored_context_packet_contract"] == (
        CANONICAL_STORED_CONTEXT_PACKET_V1.model_dump(mode="json")
    )
    assert context_explanation_expected["explainer_contract"] == (
        CANONICAL_CONTEXT_EXPLAINER_V1.model_dump(mode="json")
    )
    assert context_serialization_expected["serializer_contract"] == (
        CANONICAL_CONTEXT_SERIALIZER_V1.model_dump(mode="json")
    )
    assert task_section_expected["planner_contract"] == (
        CONTEXT_TASK_SECTION_PLANNER_V1.model_dump(mode="json")
    )
    assert task_section_serialization_expected["serializer_contract"] == (
        CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert mandatory_rules_expected["planner_contract"] == (
        MANDATORY_RULES_SECTION_PLANNER_V1.model_dump(mode="json")
    )
    assert architecture_constraints_expected["planner_contract"] == (
        ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1.model_dump(mode="json")
    )
    assert architecture_constraints_serialization_expected["serializer_contract"] == (
        CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert approved_patterns_serialization_expected["serializer_contract"] == (
        CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert context_sections_aggregation_expected["aggregation_contract"] == (
        CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1.model_dump(mode="json")
    )
    assert mandatory_rules_serialization_expected["serializer_contract"] == (
        CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert output_contract_serialization_expected["serializer_contract"] == (
        CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert warnings_serialization_expected["serializer_contract"] == (
        CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert warnings_expected["planner_contract"] == (
        HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1.model_dump(mode="json")
    )
    assert serialization_expected["serializer_contract"] == (
        CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1.model_dump(mode="json")
    )
    assert excerpt_expected["excerpting_contract"] == (
        ADMITTED_FULL_FILE_LINE_EXCERPTER_V1.model_dump(mode="json")
    )
    assert representation_expected["planner_contract"] == (
        ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1.model_dump(mode="json")
    )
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

    plan_result = DeterministicRepositoryEvidenceRepresentationPlanner().plan(
        PlanRepositoryEvidenceRepresentationsRequest(handoff=handoff)
    )
    assert isinstance(plan_result, RepositoryEvidenceRepresentationPlan)
    assert plan_result.source_handoff is handoff
    assert plan_result.planned_representations[0].source_admitted_input is result.admitted_inputs[0]
    representation_actual = {
        "planner_identity": plan_result.planner_identity.model_dump(mode="json"),
        "maximum_tokens": plan_result.maximum_tokens,
        "maximum_context_tokens": plan_result.maximum_context_tokens,
        "repository_evidence_capacity_tokens": (plan_result.repository_evidence_capacity_tokens),
        "planned_representation_tokens": plan_result.planned_representation_tokens,
        "remaining_repository_evidence_tokens": (plan_result.remaining_repository_evidence_tokens),
        "representations": [
            {
                "representation_kind": item.representation_kind.value,
                "candidate_identity": item.candidate_identity.value,
                "path": item.provenance.path,
                "lexical_rank": item.lexical_rank,
                "input_order": item.input_order,
                "representation_order": item.representation_order,
                "estimated_tokens": item.estimated_tokens,
                "content": item.content,
            }
            for item in plan_result.planned_representations
        ],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert representation_actual == representation_expected["result"]

    excerpt_result = DeterministicRepositoryEvidenceFileExcerpter().excerpt(
        ExcerptRepositoryEvidenceFilesRequest(
            representation_result=plan_result,
        )
    )
    assert isinstance(excerpt_result, RepositoryEvidenceExcerptPlan)
    assert excerpt_result.source_representation_plan is plan_result
    source_representation = plan_result.planned_representations[0]
    assert excerpt_result.excerpts[0].source_representation is source_representation
    excerpt_actual = {
        "excerpting_identity": excerpt_result.excerpting_identity.model_dump(mode="json"),
        "estimator_identity": excerpt_result.estimator_identity.model_dump(mode="json"),
        "maximum_tokens": excerpt_result.maximum_tokens,
        "maximum_context_tokens": excerpt_result.maximum_context_tokens,
        "repository_evidence_capacity_tokens": (excerpt_result.repository_evidence_capacity_tokens),
        "planned_representation_tokens": excerpt_result.planned_representation_tokens,
        "excerpt_tokens": excerpt_result.excerpt_tokens,
        "remaining_repository_evidence_tokens": (
            excerpt_result.remaining_repository_evidence_tokens
        ),
        "excerpts": [
            {
                "excerpt_kind": item.excerpt_kind.value,
                "candidate_identity": item.candidate_identity.value,
                "path": item.provenance.path,
                "lexical_rank": item.lexical_rank,
                "input_order": item.input_order,
                "representation_order": item.representation_order,
                "excerpt_order": item.excerpt_order,
                "line_range": item.line_range.model_dump(mode="json"),
                "estimated_tokens": item.estimated_tokens,
                "content": item.content,
            }
            for item in excerpt_result.excerpts
        ],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert excerpt_actual == excerpt_expected["result"]

    serialized_result = DeterministicRepositoryEvidenceSerializer().serialize(
        SerializeRepositoryEvidenceRequest(excerpt_result=excerpt_result)
    )
    assert isinstance(serialized_result, SerializedRepositoryEvidenceSection)
    assert serialized_result.source_excerpt_plan is excerpt_result
    source_excerpt = excerpt_result.excerpts[0]
    assert serialized_result.items[0].source_excerpt is source_excerpt
    serialization_actual = {
        "serializer_identity": serialized_result.serializer_identity.model_dump(mode="json"),
        "section": serialized_result.section.value,
        "estimator_identity": serialized_result.estimator_identity.model_dump(mode="json"),
        "maximum_tokens": serialized_result.maximum_tokens,
        "maximum_context_tokens": serialized_result.maximum_context_tokens,
        "repository_evidence_capacity_tokens": (
            serialized_result.repository_evidence_capacity_tokens
        ),
        "planned_representation_tokens": serialized_result.planned_representation_tokens,
        "excerpt_tokens": serialized_result.excerpt_tokens,
        "serialized_tokens": serialized_result.serialized_tokens,
        "remaining_repository_evidence_tokens": (
            serialized_result.remaining_repository_evidence_tokens
        ),
        "items": [
            {
                "candidate_identity": item.candidate_identity.value,
                "path": item.path,
                "inclusion_reason": item.inclusion_reason.value,
                "lexical_rank": item.lexical_rank,
                "input_order": item.input_order,
                "representation_order": item.representation_order,
                "excerpt_order": item.excerpt_order,
                "section_order": item.section_order,
                "line_range": item.line_range.model_dump(mode="json"),
                "estimator_identity": item.estimator_identity.model_dump(mode="json"),
                "estimated_tokens": item.estimated_tokens,
                "content": item.content,
            }
            for item in serialized_result.items
        ],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert serialization_actual == serialization_expected["result"]

    warnings_result = DeterministicRepositoryWarningsSectionPlanner().plan(
        PlanRepositoryWarningsSectionRequest(
            repository_evidence_result=serialized_result,
        )
    )
    assert isinstance(warnings_result, RepositoryWarningsSectionPlan)
    assert warnings_result.source_repository_evidence_section is serialized_result
    source_exclusion = result.excluded_candidates[0]
    assert warnings_result.warnings[0].source_exclusion is source_exclusion
    warnings_actual = {
        "planner_identity": warnings_result.planner_identity.model_dump(mode="json"),
        "section": warnings_result.section.value,
        "source_serializer_identity_preserved": (
            warnings_result.source_repository_evidence_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "warnings": [
            {
                "candidate_identity": item.candidate_identity.model_dump(mode="json"),
                "path": item.path,
                "provenance": item.provenance.model_dump(mode="json"),
                "exclusion_reasons": [
                    reason.model_dump(mode="json") for reason in item.exclusion_reasons
                ],
                "evidence_order": item.evidence_order,
                "warning_order": item.warning_order,
            }
            for item in warnings_result.warnings
        ],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert warnings_actual == warnings_expected["result"]

    serialized_warnings = DeterministicRepositoryWarningsSerializer().serialize(
        SerializeRepositoryWarningsRequest(warnings_result=warnings_result)
    )
    assert isinstance(serialized_warnings, SerializedRepositoryWarningsSection)
    assert serialized_warnings.source_warnings_plan is warnings_result
    assert serialized_warnings.items[0].source_warning is warnings_result.warnings[0]
    serialized_warnings_actual = {
        "serializer_identity": serialized_warnings.serializer_identity.model_dump(mode="json"),
        "section": serialized_warnings.section.value,
        "source_planner_identity_preserved": (
            serialized_warnings.source_warnings_plan.planner_identity.model_dump(mode="json")
        ),
        "source_repository_evidence_serializer_identity_preserved": (
            serialized_warnings.source_warnings_plan.source_repository_evidence_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "items": [
            {
                "candidate_identity": item.candidate_identity.model_dump(mode="json"),
                "path": item.path,
                "provenance": item.provenance.model_dump(mode="json"),
                "exclusion_reasons": [
                    reason.model_dump(mode="json") for reason in item.exclusion_reasons
                ],
                "evidence_order": item.evidence_order,
                "warning_order": item.warning_order,
                "section_order": item.section_order,
            }
            for item in serialized_warnings.items
        ],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert serialized_warnings_actual == warnings_serialization_expected["result"]

    output_contract = DeterministicOutputContractSectionPlanner().plan(
        PlanOutputContractSectionRequest(repository_warnings_result=serialized_warnings)
    )
    assert isinstance(output_contract, OutputContractSectionPlan)
    assert output_contract.source_repository_warnings_section is serialized_warnings
    output_contract_actual = {
        "planner_identity": output_contract.planner_identity.model_dump(mode="json"),
        "section": output_contract.section.value,
        "source_warnings_serializer_identity_preserved": (
            output_contract.source_repository_warnings_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "required_response_elements": [
            item.model_dump(mode="json") for item in output_contract.required_response_elements
        ],
        "prohibitions": [item.model_dump(mode="json") for item in output_contract.prohibitions],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert output_contract_actual == output_contract_expected["result"]

    serialized_output_contract = DeterministicOutputContractSerializer().serialize(
        SerializeOutputContractRequest(output_contract_result=output_contract)
    )
    assert isinstance(serialized_output_contract, SerializedOutputContractSection)
    assert serialized_output_contract.source_output_contract_plan is output_contract
    assert (
        serialized_output_contract.required_response_elements[0].source_directive
        is (output_contract.required_response_elements[0])
    )
    assert (
        serialized_output_contract.prohibitions[0].source_directive
        is (output_contract.prohibitions[0])
    )
    output_contract_serialization_actual = {
        "serializer_identity": serialized_output_contract.serializer_identity.model_dump(
            mode="json"
        ),
        "section": serialized_output_contract.section.value,
        "source_planner_identity_preserved": (
            serialized_output_contract.source_output_contract_plan.planner_identity.model_dump(
                mode="json"
            )
        ),
        "source_warnings_serializer_identity_preserved": (
            serialized_output_contract.source_output_contract_plan.source_repository_warnings_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "required_response_elements": [
            {
                "identity": item.identity.value,
                "directive_order": item.directive_order,
                "section_order": item.section_order,
            }
            for item in serialized_output_contract.required_response_elements
        ],
        "prohibitions": [
            {
                "identity": item.identity.value,
                "directive_order": item.directive_order,
                "section_order": item.section_order,
            }
            for item in serialized_output_contract.prohibitions
        ],
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert output_contract_serialization_actual == output_contract_serialization_expected["result"]

    serialized_context = DeterministicContextSerializer().serialize(
        SerializeContextRequest(output_contract_result=serialized_output_contract)
    )
    assert isinstance(serialized_context, SerializedContext)
    assert serialized_context.output_contract_section is serialized_output_contract
    context_serialization_actual = {
        "serializer_identity": serialized_context.serializer_identity.model_dump(mode="json"),
        "complete_output_contract_section_preserved": (
            serialized_context.output_contract_section.model_dump(mode="json")
            == serialized_output_contract.model_dump(mode="json")
        ),
        "source_output_contract_serializer_identity_preserved": (
            serialized_context.output_contract_section.serializer_identity.model_dump(mode="json")
        ),
        "source_warnings_serializer_identity_preserved": (
            serialized_context.output_contract_section.source_output_contract_plan.source_repository_warnings_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert context_serialization_actual == context_serialization_expected["result"]

    task_section = DeterministicContextTaskSectionPlanner().plan(
        PlanContextTaskSectionRequest(
            context_result=serialized_context,
            task_text=candidate_fixture["task"],
        )
    )
    assert isinstance(task_section, ContextTaskSectionPlan)
    classification = serialized_context_task_classification(serialized_context)
    assert task_section.source_context is serialized_context
    assert task_section.classification is classification
    task_section_actual = {
        "planner_identity": task_section.planner_identity.model_dump(mode="json"),
        "section": task_section.section.value,
        "task_text": task_section.task_text,
        "classification": {
            "stack": task_section.classification.stack.value,
            "intent": task_section.classification.intent.value,
            "artifact_target": task_section.classification.artifact_target.value,
            "feature_module": task_section.classification.feature_module,
            "risk": task_section.classification.risk.value,
        },
        "complete_source_context_preserved": (
            task_section.source_context.model_dump(mode="json")
            == serialized_context.model_dump(mode="json")
        ),
        "source_context_serializer_identity_preserved": (
            task_section.source_context.serializer_identity.model_dump(mode="json")
        ),
    }
    assert task_section_actual == task_section_expected["result"]

    serialized_task_section = DeterministicContextTaskSectionSerializer().serialize(
        SerializeContextTaskSectionRequest(task_section_result=task_section)
    )
    assert isinstance(serialized_task_section, SerializedContextTaskSection)
    assert serialized_task_section.source_task_section_plan is task_section
    assert serialized_task_section.classification is task_section.classification
    task_section_serialization_actual = {
        "serializer_identity": serialized_task_section.serializer_identity.model_dump(mode="json"),
        "section": serialized_task_section.section.value,
        "task_text": serialized_task_section.task_text,
        "classification": {
            "stack": serialized_task_section.classification.stack.value,
            "intent": serialized_task_section.classification.intent.value,
            "artifact_target": serialized_task_section.classification.artifact_target.value,
            "feature_module": serialized_task_section.classification.feature_module,
            "risk": serialized_task_section.classification.risk.value,
        },
        "complete_plan_preserved": (
            serialized_task_section.source_task_section_plan.model_dump(mode="json")
            == task_section.model_dump(mode="json")
        ),
        "complete_source_context_preserved": (
            serialized_task_section.source_task_section_plan.source_context.model_dump(mode="json")
            == serialized_context.model_dump(mode="json")
        ),
        "source_planner_identity_preserved": (
            serialized_task_section.source_task_section_plan.planner_identity.model_dump(
                mode="json"
            )
        ),
    }
    assert task_section_serialization_actual == task_section_serialization_expected["result"]

    knowledge_inventory = tuple(
        KnowledgeItem.model_validate(item)
        for item in mandatory_rules_expected["knowledge_inventory"]
    )
    mandatory_rules = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=serialized_task_section,
            knowledge_inventory=knowledge_inventory,
        )
    )
    assert isinstance(mandatory_rules, MandatoryRulesSectionPlan)
    assert mandatory_rules.source_task_section is serialized_task_section
    mandatory_rules_actual = {
        "planner_identity": mandatory_rules.planner_identity.model_dump(mode="json"),
        "section": mandatory_rules.section.value,
        "selected_rules": [
            {
                "id": item.id,
                "origin": item.origin.value,
                "source": item.source,
                "content": item.content,
            }
            for item in mandatory_rules.mandatory_rules
        ],
        "complete_knowledge_inventory_preserved": (
            mandatory_rules.knowledge_inventory == knowledge_inventory
        ),
        "complete_source_task_section_preserved": (
            mandatory_rules.source_task_section.model_dump(mode="json")
            == serialized_task_section.model_dump(mode="json")
        ),
        "source_task_serializer_identity_preserved": (
            mandatory_rules.source_task_section.serializer_identity.model_dump(mode="json")
        ),
    }
    assert mandatory_rules_actual == mandatory_rules_expected["result"]

    serialized_mandatory_rules = DeterministicContextMandatoryRulesSectionSerializer().serialize(
        SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=mandatory_rules)
    )
    assert isinstance(serialized_mandatory_rules, SerializedMandatoryRulesSection)
    assert serialized_mandatory_rules.source_mandatory_rules_plan is mandatory_rules
    assert all(
        item.source_rule is source_rule
        for item, source_rule in zip(
            serialized_mandatory_rules.items,
            mandatory_rules.mandatory_rules,
            strict=True,
        )
    )
    mandatory_rules_serialization_actual = {
        "serializer_identity": serialized_mandatory_rules.serializer_identity.model_dump(
            mode="json"
        ),
        "section": serialized_mandatory_rules.section.value,
        "items": [
            {
                "id": item.id,
                "origin": item.origin.value,
                "source": item.source,
                "content": item.content,
                "section_order": item.section_order,
            }
            for item in serialized_mandatory_rules.items
        ],
        "complete_plan_preserved": (
            serialized_mandatory_rules.source_mandatory_rules_plan.model_dump(mode="json")
            == mandatory_rules.model_dump(mode="json")
        ),
        "complete_knowledge_inventory_preserved": (
            serialized_mandatory_rules.source_mandatory_rules_plan.knowledge_inventory
            == knowledge_inventory
        ),
        "complete_source_task_section_preserved": (
            serialized_mandatory_rules.source_mandatory_rules_plan.source_task_section.model_dump(
                mode="json"
            )
            == serialized_task_section.model_dump(mode="json")
        ),
        "source_planner_identity_preserved": (
            serialized_mandatory_rules.source_mandatory_rules_plan.planner_identity.model_dump(
                mode="json"
            )
        ),
    }
    assert mandatory_rules_serialization_actual == mandatory_rules_serialization_expected["result"]

    architecture_constraints = DeterministicContextArchitectureConstraintsSectionPlanner().plan(
        PlanContextArchitectureConstraintsSectionRequest(
            mandatory_rules_section_result=serialized_mandatory_rules
        )
    )
    assert isinstance(architecture_constraints, ArchitectureConstraintsSectionPlan)
    assert architecture_constraints.source_mandatory_rules_section is serialized_mandatory_rules
    architecture_constraints_actual = {
        "planner_identity": architecture_constraints.planner_identity.model_dump(mode="json"),
        "section": architecture_constraints.section.value,
        "selected_constraints": [
            {
                "id": item.id,
                "origin": item.origin.value,
                "source": item.source,
                "content": item.content,
            }
            for item in architecture_constraints.architecture_constraints
        ],
        "excluded_as_mandatory_rule_ids": list(
            architecture_constraints.excluded_as_mandatory_rule_ids
        ),
        "complete_source_mandatory_rules_section_preserved": (
            architecture_constraints.source_mandatory_rules_section.model_dump(mode="json")
            == serialized_mandatory_rules.model_dump(mode="json")
        ),
        "complete_knowledge_inventory_preserved": (
            architecture_constraints.source_mandatory_rules_section.source_mandatory_rules_plan.knowledge_inventory
            == knowledge_inventory
        ),
        "source_mandatory_rules_serializer_identity_preserved": (
            architecture_constraints.source_mandatory_rules_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
    }
    assert architecture_constraints_actual == architecture_constraints_expected["result"]

    serialized_architecture_constraints = (
        DeterministicContextArchitectureConstraintsSectionSerializer().serialize(
            SerializeContextArchitectureConstraintsSectionRequest(
                architecture_constraints_result=architecture_constraints
            )
        )
    )
    assert isinstance(
        serialized_architecture_constraints,
        SerializedArchitectureConstraintsSection,
    )
    assert (
        serialized_architecture_constraints.source_architecture_constraints_plan
        is architecture_constraints
    )
    architecture_constraints_serialization_actual = {
        "serializer_identity": (
            serialized_architecture_constraints.serializer_identity.model_dump(mode="json")
        ),
        "section": serialized_architecture_constraints.section.value,
        "items": [
            {
                "id": item.id,
                "origin": item.origin.value,
                "source": item.source,
                "content": item.content,
                "section_order": item.section_order,
            }
            for item in serialized_architecture_constraints.items
        ],
        "excluded_as_mandatory_rule_ids": list(
            serialized_architecture_constraints.excluded_as_mandatory_rule_ids
        ),
        "complete_plan_preserved": (
            serialized_architecture_constraints.source_architecture_constraints_plan.model_dump(
                mode="json"
            )
            == architecture_constraints.model_dump(mode="json")
        ),
        "complete_source_mandatory_rules_section_preserved": (
            serialized_architecture_constraints.source_architecture_constraints_plan.source_mandatory_rules_section.model_dump(
                mode="json"
            )
            == serialized_mandatory_rules.model_dump(mode="json")
        ),
        "complete_knowledge_inventory_preserved": (
            serialized_architecture_constraints.source_architecture_constraints_plan.source_mandatory_rules_section.source_mandatory_rules_plan.knowledge_inventory
            == knowledge_inventory
        ),
        "source_planner_identity_preserved": (
            serialized_architecture_constraints.source_architecture_constraints_plan.planner_identity.model_dump(
                mode="json"
            )
        ),
    }
    assert (
        architecture_constraints_serialization_actual
        == architecture_constraints_serialization_expected["result"]
    )

    pattern_inventory = YamlPatternSource(
        PATTERN_REPOSITORY,
        PATTERN_REPOSITORY / "patterns",
    ).load()
    approved_patterns = DeterministicContextApprovedPatternsSectionPlanner().plan(
        PlanContextApprovedPatternsSectionRequest(
            architecture_constraints_section_result=serialized_architecture_constraints,
            pattern_inventory=pattern_inventory,
            task_intents=("add_filtering",),
            project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
        )
    )
    assert isinstance(approved_patterns, ApprovedPatternsSectionPlan)
    assert approved_patterns.source_architecture_constraints_section is (
        serialized_architecture_constraints
    )
    assert approved_patterns_expected["planner_contract"] == (
        APPROVED_PATTERNS_SECTION_PLANNER_V1.model_dump(mode="json")
    )
    approved_patterns_actual = {
        "planner_identity": approved_patterns.planner_identity.model_dump(mode="json"),
        "section": approved_patterns.section.value,
        "task_intents": list(approved_patterns.task_intents),
        "project_stack_versions": [
            item.model_dump(mode="json") for item in approved_patterns.project_stack_versions
        ],
        "decisions": [
            {
                "id": decision.pattern.id,
                "outcome": decision.outcome.value,
                "matched_intents": list(decision.matched_intents),
                "stack_checks": [check.model_dump(mode="json") for check in decision.stack_checks],
                "exclusion_reasons": [reason.value for reason in decision.exclusion_reasons],
            }
            for decision in approved_patterns.decisions
        ],
        "selected_pattern_ids": [pattern.id for pattern in approved_patterns.selected_patterns],
        "complete_pattern_inventory_preserved": (
            approved_patterns.pattern_inventory == pattern_inventory
        ),
        "complete_source_architecture_section_preserved": (
            approved_patterns.source_architecture_constraints_section
            is serialized_architecture_constraints
        ),
    }
    assert approved_patterns_actual == approved_patterns_expected["result"]

    serialized_approved_patterns = (
        DeterministicContextApprovedPatternsSectionSerializer().serialize(
            SerializeContextApprovedPatternsSectionRequest(
                approved_patterns_result=approved_patterns
            )
        )
    )
    assert isinstance(serialized_approved_patterns, SerializedApprovedPatternsSection)
    assert serialized_approved_patterns.source_approved_patterns_plan is approved_patterns
    approved_patterns_serialization_actual = {
        "serializer_identity": serialized_approved_patterns.serializer_identity.model_dump(
            mode="json"
        ),
        "section": serialized_approved_patterns.section.value,
        "items": [
            {
                **item.source_pattern.model_dump(mode="json"),
                "source_decision": {
                    "outcome": item.source_decision.outcome.value,
                    "matched_intents": list(item.source_decision.matched_intents),
                    "stack_checks": [
                        check.model_dump(mode="json") for check in item.source_decision.stack_checks
                    ],
                    "exclusion_reasons": [
                        reason.value for reason in item.source_decision.exclusion_reasons
                    ],
                },
                "section_order": item.section_order,
            }
            for item in serialized_approved_patterns.items
        ],
        "complete_plan_preserved": (
            serialized_approved_patterns.source_approved_patterns_plan is approved_patterns
        ),
        "complete_pattern_inventory_preserved": (
            serialized_approved_patterns.source_approved_patterns_plan.pattern_inventory
            == pattern_inventory
        ),
        "complete_source_architecture_section_preserved": (
            serialized_approved_patterns.source_approved_patterns_plan.source_architecture_constraints_section
            is serialized_architecture_constraints
        ),
        "source_planner_identity_preserved": (
            serialized_approved_patterns.source_approved_patterns_plan.planner_identity.model_dump(
                mode="json"
            )
        ),
    }
    assert (
        approved_patterns_serialization_actual == approved_patterns_serialization_expected["result"]
    )

    context_sections = DeterministicContextSectionsAggregator().aggregate(
        AggregateContextSectionsRequest(
            approved_patterns_section_result=serialized_approved_patterns
        )
    )
    assert isinstance(context_sections, AggregatedContextSections)
    assert context_sections.source_approved_patterns_section is serialized_approved_patterns
    expected_existing_sections = (
        serialized_task_section,
        serialized_mandatory_rules,
        serialized_architecture_constraints,
        serialized_approved_patterns,
        serialized_result,
        serialized_warnings,
        serialized_output_contract,
    )
    context_sections_aggregation_actual = {
        "aggregation_identity": context_sections.aggregation_identity.model_dump(mode="json"),
        "section_identities": [section.section.value for section in context_sections.sections],
        "section_serializer_identities": [
            section.serializer_identity.model_dump(mode="json")
            for section in context_sections.sections
        ],
        "complete_source_approved_patterns_section_preserved": (
            context_sections.source_approved_patterns_section is serialized_approved_patterns
        ),
        "exact_existing_sections_preserved": all(
            actual is existing
            for actual, existing in zip(
                context_sections.sections,
                expected_existing_sections,
                strict=True,
            )
        ),
    }
    assert context_sections_aggregation_actual == context_sections_aggregation_expected["result"]

    context_explanation = DeterministicContextExplainer().explain(
        ExplainContextRequest(context_result=serialized_context)
    )
    assert isinstance(context_explanation, ContextExplanation)
    assert context_explanation.source_context is serialized_context
    explanation_actual = {
        "explainer_identity": context_explanation.explainer_identity.model_dump(mode="json"),
        "complete_serialized_context_preserved": (
            context_explanation.source_context.model_dump(mode="json")
            == serialized_context.model_dump(mode="json")
        ),
        "source_context_serializer_identity_preserved": (
            context_explanation.source_context.serializer_identity.model_dump(mode="json")
        ),
        "source_output_contract_serializer_identity_preserved": (
            context_explanation.source_context.output_contract_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "source_warnings_serializer_identity_preserved": (
            context_explanation.source_context.output_contract_section.source_output_contract_plan.source_repository_warnings_section.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert explanation_actual == context_explanation_expected["result"]

    stored_context_packet = DeterministicStoredContextPacketBuilder().build(
        BuildStoredContextPacketRequest(explanation_result=context_explanation)
    )
    assert isinstance(stored_context_packet, StoredContextPacket)
    assert stored_context_packet.source_explanation is context_explanation
    stored_context_packet_actual = {
        "contract_identity": stored_context_packet.contract_identity.model_dump(mode="json"),
        "complete_context_explanation_preserved": (
            stored_context_packet.source_explanation.model_dump(mode="json")
            == context_explanation.model_dump(mode="json")
        ),
        "source_explainer_identity_preserved": (
            stored_context_packet.source_explanation.explainer_identity.model_dump(mode="json")
        ),
        "source_context_serializer_identity_preserved": (
            stored_context_packet.source_explanation.source_context.serializer_identity.model_dump(
                mode="json"
            )
        ),
        "budget_exclusion_identities_preserved": [
            item.candidate_identity.value for item in result.budget_exclusions
        ],
    }
    assert stored_context_packet_actual == stored_context_packet_expected["result"]
