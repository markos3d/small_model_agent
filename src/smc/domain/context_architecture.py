"""Closed contract for deterministic architecture-constraints planning."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import (
    SerializedMandatoryRulesSection,
    knowledge_scope_matches,
)
from smc.domain.knowledge import (
    KnowledgeItem,
    KnowledgeKind,
    KnowledgeOrigin,
    KnowledgePriority,
    KnowledgeScope,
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


class ArchitectureConstraintsSectionSerializerIdentity(BaseModel):
    """Stable name and version of one architecture-constraints serializer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1 = (
    ArchitectureConstraintsSectionSerializerIdentity(
        name="canonical_architecture_constraints_section",
        version=1,
    )
)


class SerializedArchitectureConstraintItem(BaseModel):
    """Canonical section item for one unchanged selected architecture decision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_constraint: KnowledgeItem
    id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    kind: KnowledgeKind
    priority: KnowledgePriority
    status: KnowledgeStatus
    origin: KnowledgeOrigin
    scope: KnowledgeScope
    tags: tuple[str, ...] = ()
    valid_from: date | None = None
    valid_until: date | None = None
    content: str = Field(min_length=1)
    source: str = Field(min_length=1)
    section_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_item(self) -> SerializedArchitectureConstraintItem:
        expected = serialized_architecture_constraint_item(
            self.source_constraint,
            self.section_order,
        )
        if self != expected:
            raise ValueError(
                "serialized architecture constraint must preserve its source decision unchanged"
            )
        return self


class SerializedArchitectureConstraintsSection(BaseModel):
    """Canonical architecture section preserving its complete selection plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_architecture_constraints_plan: ArchitectureConstraintsSectionPlan
    serializer_identity: ArchitectureConstraintsSectionSerializerIdentity
    section: ContextSectionIdentity
    items: tuple[SerializedArchitectureConstraintItem, ...] = ()
    excluded_as_mandatory_rule_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_section(self) -> SerializedArchitectureConstraintsSection:
        if self.serializer_identity != CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1:
            raise ValueError(
                "architecture-constraints section requires the supported serializer identity"
            )
        if self.section is not ContextSectionIdentity.ARCHITECTURE:
            raise ValueError(
                "serialized architecture constraints must use the architecture identity"
            )

        source = self.source_architecture_constraints_plan
        expected_items = tuple(
            serialized_architecture_constraint_item(constraint, section_order)
            for section_order, constraint in enumerate(
                source.architecture_constraints,
                start=1,
            )
        )
        if self.items != expected_items:
            raise ValueError(
                "serialized architecture constraints must preserve every selected decision "
                "in plan order"
            )
        if self.excluded_as_mandatory_rule_ids != source.excluded_as_mandatory_rule_ids:
            raise ValueError(
                "serialized architecture constraints must preserve mandatory-rule exclusions"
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


def serialized_architecture_constraint_item(
    constraint: KnowledgeItem,
    section_order: int,
) -> SerializedArchitectureConstraintItem:
    """Project one selected decision into its complete unchanged structured form."""

    return SerializedArchitectureConstraintItem.model_construct(
        source_constraint=constraint,
        id=constraint.id,
        kind=constraint.kind,
        priority=constraint.priority,
        status=constraint.status,
        origin=constraint.origin,
        scope=constraint.scope,
        tags=constraint.tags,
        valid_from=constraint.valid_from,
        valid_until=constraint.valid_until,
        content=constraint.content,
        source=constraint.source,
        section_order=section_order,
    )
