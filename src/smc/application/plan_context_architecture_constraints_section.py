"""Plan architecture constraints from the structured mandatory-rules section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.serialize_context_mandatory_rules_section import (
    ContextMandatoryRulesSectionSerializationResult,
)
from smc.domain.context_architecture import (
    ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
    ArchitectureConstraintsSectionPlan,
    architecture_constraint_mandatory_overlap_ids,
    select_architecture_constraints,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_mandatory_rules import SerializedMandatoryRulesSection
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextArchitectureConstraintsSectionPlanningResult = (
    ArchitectureConstraintsSectionPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanContextArchitectureConstraintsSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mandatory_rules_section_result: ContextMandatoryRulesSectionSerializationResult


class DeterministicContextArchitectureConstraintsSectionPlanner:
    """Expose the complete versioned architecture-selection policy."""

    def plan(
        self,
        request: PlanContextArchitectureConstraintsSectionRequest,
    ) -> ContextArchitectureConstraintsSectionPlanningResult:
        source = request.mandatory_rules_section_result
        if not isinstance(source, SerializedMandatoryRulesSection):
            return source

        return ArchitectureConstraintsSectionPlan(
            source_mandatory_rules_section=source,
            planner_identity=ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
            section=ContextSectionIdentity.ARCHITECTURE,
            architecture_constraints=select_architecture_constraints(source),
            excluded_as_mandatory_rule_ids=architecture_constraint_mandatory_overlap_ids(source),
        )
