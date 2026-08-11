"""End-to-end deterministic application composition for JSON context production."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.aggregate_context_sections import (
    AggregateContextSectionsRequest,
    DeterministicContextSectionsAggregator,
)
from smc.application.allocate_context_section_budgets import (
    AllocateContextSectionBudgetsRequest,
    DeterministicContextSectionBudgetAllocator,
)
from smc.application.estimate_repository_context_input_tokens import (
    DeterministicRepositoryContextInputTokenEstimator,
    EstimateRepositoryContextInputTokensRequest,
)
from smc.application.excerpt_repository_evidence_files import (
    DeterministicRepositoryEvidenceFileExcerpter,
    ExcerptRepositoryEvidenceFilesRequest,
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
from smc.application.ports.context_json_token_estimator import ContextJsonTokenEstimatorPort
from smc.application.ports.repository_context_content import RepositoryContextContentPort
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimatorPort,
)
from smc.application.produce_context_json import (
    DeterministicContextJsonProductionCoordinator,
    ProduceContextJsonRequest,
)
from smc.application.respond_to_context_json_budget import ContextJsonBudgetResponseResult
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
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.knowledge import KnowledgeItem
from smc.domain.pattern import Pattern


class RunContextJsonUseCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_text: str = Field(strict=True)
    artifacts: tuple[RepositoryArtifact, ...]
    known_feature_modules: tuple[str, ...] = ()
    maximum_included_candidates: int = Field(gt=0, strict=True)
    maximum_tokens: int = Field(gt=0, strict=True)
    model_output_reserve_tokens: int = Field(ge=0, strict=True)
    knowledge_inventory: tuple[KnowledgeItem, ...]
    pattern_inventory: tuple[Pattern, ...]
    task_intents: tuple[str, ...] = Field(min_length=1)
    project_stack_versions: tuple[ProjectStackVersion, ...] = Field(min_length=1)


class DeterministicContextJsonUseCase:
    """Compose existing context stages into one independently budgeted JSON result."""

    def __init__(
        self,
        content_reader: RepositoryContextContentPort,
        repository_token_estimator: RepositoryContextTokenEstimatorPort,
        json_token_estimator: ContextJsonTokenEstimatorPort,
    ) -> None:
        self._loader = DeterministicRepositoryContextInputLoader(content_reader)
        self._repository_estimator = DeterministicRepositoryContextInputTokenEstimator(
            repository_token_estimator
        )
        self._json_producer = DeterministicContextJsonProductionCoordinator(json_token_estimator)

    def run(self, request: RunContextJsonUseCaseRequest) -> ContextJsonBudgetResponseResult:
        retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
            RunRepositoryCandidateRetrievalRequest(
                text=request.task_text,
                artifacts=request.artifacts,
                known_feature_modules=request.known_feature_modules,
            )
        )
        selection = DeterministicRepositoryCandidateSelector().select(
            SelectRepositoryCandidatesRequest(
                retrieval=retrieval,
                maximum_included_candidates=request.maximum_included_candidates,
            )
        )
        plan = DeterministicRepositoryContextInputPlanner().plan(
            PlanRepositoryContextInputsRequest(selection=selection)
        )
        loaded = self._loader.load(LoadRepositoryContextInputsRequest(plan=plan))
        estimated = self._repository_estimator.estimate(
            EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
        )
        allocation = DeterministicContextSectionBudgetAllocator().allocate(
            AllocateContextSectionBudgetsRequest(
                maximum_tokens=request.maximum_tokens,
                model_output_reserve_tokens=request.model_output_reserve_tokens,
            )
        )
        handoff = DeterministicRepositoryEvidenceSectionBudgetHandoff().handoff(
            HandoffRepositoryEvidenceSectionBudgetRequest(
                section_budget_allocation=allocation,
                estimated_inputs=estimated,
            )
        )
        representations = DeterministicRepositoryEvidenceRepresentationPlanner().plan(
            PlanRepositoryEvidenceRepresentationsRequest(handoff=handoff)
        )
        excerpts = DeterministicRepositoryEvidenceFileExcerpter().excerpt(
            ExcerptRepositoryEvidenceFilesRequest(representation_result=representations)
        )
        repository_evidence = DeterministicRepositoryEvidenceSerializer().serialize(
            SerializeRepositoryEvidenceRequest(excerpt_result=excerpts)
        )
        warnings = DeterministicRepositoryWarningsSectionPlanner().plan(
            PlanRepositoryWarningsSectionRequest(repository_evidence_result=repository_evidence)
        )
        serialized_warnings = DeterministicRepositoryWarningsSerializer().serialize(
            SerializeRepositoryWarningsRequest(warnings_result=warnings)
        )
        output_contract = DeterministicOutputContractSectionPlanner().plan(
            PlanOutputContractSectionRequest(repository_warnings_result=serialized_warnings)
        )
        serialized_output_contract = DeterministicOutputContractSerializer().serialize(
            SerializeOutputContractRequest(output_contract_result=output_contract)
        )
        context = DeterministicContextSerializer().serialize(
            SerializeContextRequest(output_contract_result=serialized_output_contract)
        )
        task = DeterministicContextTaskSectionPlanner().plan(
            PlanContextTaskSectionRequest(
                context_result=context,
                task_text=request.task_text,
            )
        )
        serialized_task = DeterministicContextTaskSectionSerializer().serialize(
            SerializeContextTaskSectionRequest(task_section_result=task)
        )
        mandatory_rules = DeterministicContextMandatoryRulesSectionPlanner().plan(
            PlanContextMandatoryRulesSectionRequest(
                task_section_result=serialized_task,
                knowledge_inventory=request.knowledge_inventory,
            )
        )
        serialized_mandatory_rules = (
            DeterministicContextMandatoryRulesSectionSerializer().serialize(
                SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=mandatory_rules)
            )
        )
        architecture = DeterministicContextArchitectureConstraintsSectionPlanner().plan(
            PlanContextArchitectureConstraintsSectionRequest(
                mandatory_rules_section_result=serialized_mandatory_rules
            )
        )
        serialized_architecture = (
            DeterministicContextArchitectureConstraintsSectionSerializer().serialize(
                SerializeContextArchitectureConstraintsSectionRequest(
                    architecture_constraints_result=architecture
                )
            )
        )
        patterns = DeterministicContextApprovedPatternsSectionPlanner().plan(
            PlanContextApprovedPatternsSectionRequest(
                architecture_constraints_section_result=serialized_architecture,
                pattern_inventory=request.pattern_inventory,
                task_intents=request.task_intents,
                project_stack_versions=request.project_stack_versions,
            )
        )
        serialized_patterns = DeterministicContextApprovedPatternsSectionSerializer().serialize(
            SerializeContextApprovedPatternsSectionRequest(approved_patterns_result=patterns)
        )
        sections = DeterministicContextSectionsAggregator().aggregate(
            AggregateContextSectionsRequest(approved_patterns_section_result=serialized_patterns)
        )
        return self._json_producer.produce(
            ProduceContextJsonRequest(context_sections_result=sections)
        )
