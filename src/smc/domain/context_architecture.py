"""Closed contract for deterministic architecture-constraints planning."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import (
    SerializedMandatoryRulesSection,
    knowledge_scope_matches,
)
from smc.domain.knowledge import (
    KnowledgeItem,
    KnowledgeKind,
    KnowledgeStatus,
    order_knowledge_by_precedence,
)


class ArchitectureConstraintsSectionPlannerIdentity(BaseModel):
    """Stable name and version of one architecture-constraints planner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1 = ArchitectureConstraintsSectionPlannerIdentity(
    name="classified_task_architecture_constraints",
    version=1,
)


class ArchitectureConstraintsSectionPlan(BaseModel):
    """Selected non-duplicated architecture decisions with their complete source chain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_mandatory_rules_section: SerializedMandatoryRulesSection
    planner_identity: ArchitectureConstraintsSectionPlannerIdentity
    section: ContextSectionIdentity
    architecture_constraints: tuple[KnowledgeItem, ...]
    excluded_as_mandatory_rule_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_plan(self) -> ArchitectureConstraintsSectionPlan:
        if self.planner_identity != ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1:
            raise ValueError(
                "architecture-constraints plan requires the supported planner identity"
            )
        if self.section is not ContextSectionIdentity.ARCHITECTURE:
            raise ValueError(
                "architecture-constraints plan must use the architecture section identity"
            )

        expected = select_architecture_constraints(self.source_mandatory_rules_section)
        if self.architecture_constraints != expected:
            raise ValueError(
                "architecture-constraints plan must preserve the exact scoped selection"
            )
        expected_excluded_ids = architecture_constraint_mandatory_overlap_ids(
            self.source_mandatory_rules_section
        )
        if self.excluded_as_mandatory_rule_ids != expected_excluded_ids:
            raise ValueError(
                "architecture-constraints plan must expose exact mandatory-rule overlap"
            )
        return self


def select_architecture_constraints(
    source: SerializedMandatoryRulesSection,
) -> tuple[KnowledgeItem, ...]:
    """Select active scoped decisions not already emitted as mandatory rules."""

    mandatory_rule_ids = frozenset(
        item.id for item in source.source_mandatory_rules_plan.mandatory_rules
    )
    inventory = source.source_mandatory_rules_plan.knowledge_inventory
    classification = source.source_mandatory_rules_plan.source_task_section.classification
    selected = (
        item
        for item in inventory
        if item.status is KnowledgeStatus.ACTIVE
        and item.kind is KnowledgeKind.ARCHITECTURE_DECISION
        and item.id not in mandatory_rule_ids
        and knowledge_scope_matches(item.scope, classification)
    )
    return order_knowledge_by_precedence(selected)


def architecture_constraint_mandatory_overlap_ids(
    source: SerializedMandatoryRulesSection,
) -> tuple[str, ...]:
    """Expose architecture decisions omitted because the mandatory section owns them."""

    return tuple(
        item.id
        for item in source.source_mandatory_rules_plan.mandatory_rules
        if item.kind is KnowledgeKind.ARCHITECTURE_DECISION
    )
