"""Plan approved patterns from explicit task-intent and project-stack evidence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.application.serialize_context_architecture_constraints_section import (
    ContextArchitectureConstraintsSectionSerializationResult,
)
from smc.domain.context_architecture import SerializedArchitectureConstraintsSection
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_patterns import (
    APPROVED_PATTERNS_SECTION_PLANNER_V1,
    ApprovedPatternsSectionPlan,
    ProjectStackVersion,
    normalize_project_stack_versions,
    normalize_task_intents,
    plan_pattern_selection,
)
from smc.domain.pattern import Pattern
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
)

type ContextApprovedPatternsSectionPlanningResult = (
    ApprovedPatternsSectionPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanContextApprovedPatternsSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    architecture_constraints_section_result: (
        ContextArchitectureConstraintsSectionSerializationResult
    )
    pattern_inventory: tuple[Pattern, ...]
    task_intents: tuple[str, ...] = Field(min_length=1)
    project_stack_versions: tuple[ProjectStackVersion, ...] = Field(min_length=1)

    @field_validator("task_intents")
    @classmethod
    def validate_task_intents(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return normalize_task_intents(values)

    @field_validator("project_stack_versions")
    @classmethod
    def validate_project_stack_versions(
        cls, values: tuple[ProjectStackVersion, ...]
    ) -> tuple[ProjectStackVersion, ...]:
        return normalize_project_stack_versions(values)

    @model_validator(mode="after")
    def validate_inventory(self) -> PlanContextApprovedPatternsSectionRequest:
        identifiers = tuple(pattern.id for pattern in self.pattern_inventory)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("pattern inventory must not contain duplicate identifiers")
        return self


class DeterministicContextApprovedPatternsSectionPlanner:
    """Expose the complete versioned approved-pattern selection policy."""

    def plan(
        self,
        request: PlanContextApprovedPatternsSectionRequest,
    ) -> ContextApprovedPatternsSectionPlanningResult:
        source = request.architecture_constraints_section_result
        if not isinstance(source, SerializedArchitectureConstraintsSection):
            return source

        decisions = plan_pattern_selection(
            request.pattern_inventory,
            request.task_intents,
            request.project_stack_versions,
        )
        return ApprovedPatternsSectionPlan(
            source_architecture_constraints_section=source,
            planner_identity=APPROVED_PATTERNS_SECTION_PLANNER_V1,
            section=ContextSectionIdentity.PATTERNS,
            pattern_inventory=request.pattern_inventory,
            task_intents=request.task_intents,
            project_stack_versions=request.project_stack_versions,
            decisions=decisions,
            selected_patterns=tuple(
                decision.pattern for decision in decisions if not decision.exclusion_reasons
            ),
        )
