"""Plan mandatory rules from a structured task section and validated inventory."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, model_validator

from smc.application.serialize_context_task_section import ContextTaskSectionSerializationResult
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_mandatory_rules import (
    MANDATORY_RULES_SECTION_PLANNER_V1,
    MandatoryRulesSectionPlan,
    select_mandatory_rules,
)
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.knowledge import KnowledgeItem
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextMandatoryRulesSectionPlanningResult = (
    MandatoryRulesSectionPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanContextMandatoryRulesSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_section_result: ContextTaskSectionSerializationResult
    knowledge_inventory: tuple[KnowledgeItem, ...]

    @model_validator(mode="after")
    def validate_inventory(self) -> PlanContextMandatoryRulesSectionRequest:
        identifiers = tuple(item.id for item in self.knowledge_inventory)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("knowledge inventory must not contain duplicate identifiers")
        return self


class DeterministicContextMandatoryRulesSectionPlanner:
    """Hide conservative task-scope matching behind one planning interface."""

    def plan(
        self,
        request: PlanContextMandatoryRulesSectionRequest,
    ) -> ContextMandatoryRulesSectionPlanningResult:
        source = request.task_section_result
        if not isinstance(source, SerializedContextTaskSection):
            return source

        return MandatoryRulesSectionPlan(
            source_task_section=source,
            knowledge_inventory=request.knowledge_inventory,
            planner_identity=MANDATORY_RULES_SECTION_PLANNER_V1,
            section=ContextSectionIdentity.MANDATORY_RULES,
            mandatory_rules=select_mandatory_rules(
                request.knowledge_inventory,
                source.classification,
            ),
        )
