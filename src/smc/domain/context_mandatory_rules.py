"""Closed contracts for deterministic mandatory-rule planning and serialization."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.knowledge import (
    KnowledgeItem,
    KnowledgeKind,
    KnowledgeOrigin,
    KnowledgePriority,
    KnowledgeScope,
    KnowledgeStatus,
    order_knowledge_by_precedence,
)
from smc.domain.task_classification import TaskArtifactTarget, TaskClassification, TaskStack


class MandatoryRulesSectionPlannerIdentity(BaseModel):
    """Stable name and version of one mandatory-rules planner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


MANDATORY_RULES_SECTION_PLANNER_V1 = MandatoryRulesSectionPlannerIdentity(
    name="classified_task_mandatory_rules",
    version=1,
)


class MandatoryRulesSectionPlan(BaseModel):
    """Selected mandatory rules with their complete task and inventory sources."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_task_section: SerializedContextTaskSection
    knowledge_inventory: tuple[KnowledgeItem, ...]
    planner_identity: MandatoryRulesSectionPlannerIdentity
    section: ContextSectionIdentity
    mandatory_rules: tuple[KnowledgeItem, ...]

    @model_validator(mode="after")
    def validate_plan(self) -> MandatoryRulesSectionPlan:
        if self.planner_identity != MANDATORY_RULES_SECTION_PLANNER_V1:
            raise ValueError("mandatory-rules plan requires the supported planner identity")
        if self.section is not ContextSectionIdentity.MANDATORY_RULES:
            raise ValueError("mandatory-rules plan must use the mandatory-rules section identity")
        identifiers = tuple(item.id for item in self.knowledge_inventory)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("knowledge inventory must not contain duplicate identifiers")
        expected = select_mandatory_rules(
            self.knowledge_inventory,
            self.source_task_section.classification,
        )
        if self.mandatory_rules != expected:
            raise ValueError("mandatory-rules plan must preserve the exact scoped selection")
        return self


class MandatoryRulesSectionSerializerIdentity(BaseModel):
    """Stable name and version of one mandatory-rules serializer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1 = MandatoryRulesSectionSerializerIdentity(
    name="canonical_mandatory_rules_section",
    version=1,
)


class SerializedMandatoryRuleItem(BaseModel):
    """Canonical section item for one unchanged selected knowledge rule."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_rule: KnowledgeItem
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
    def validate_item(self) -> SerializedMandatoryRuleItem:
        expected = serialized_mandatory_rule_item(self.source_rule, self.section_order)
        if self != expected:
            raise ValueError("serialized mandatory rule must preserve its source rule unchanged")
        return self


class SerializedMandatoryRulesSection(BaseModel):
    """Canonical structured mandatory-rules section preserving its complete plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_mandatory_rules_plan: MandatoryRulesSectionPlan
    serializer_identity: MandatoryRulesSectionSerializerIdentity
    section: ContextSectionIdentity
    items: tuple[SerializedMandatoryRuleItem, ...] = ()

    @model_validator(mode="after")
    def validate_section(self) -> SerializedMandatoryRulesSection:
        if self.serializer_identity != CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1:
            raise ValueError("mandatory-rules section requires the supported serializer identity")
        if self.section is not ContextSectionIdentity.MANDATORY_RULES:
            raise ValueError("serialized mandatory rules must use the mandatory-rules identity")

        expected_items = tuple(
            serialized_mandatory_rule_item(rule, section_order)
            for section_order, rule in enumerate(
                self.source_mandatory_rules_plan.mandatory_rules,
                start=1,
            )
        )
        if self.items != expected_items:
            raise ValueError(
                "serialized mandatory-rule items must preserve every selected rule in plan order"
            )
        return self


def select_mandatory_rules(
    inventory: tuple[KnowledgeItem, ...],
    classification: TaskClassification,
) -> tuple[KnowledgeItem, ...]:
    """Select active mandatory knowledge under the version 1 conservative scope policy."""

    selected = (
        item
        for item in inventory
        if item.status is KnowledgeStatus.ACTIVE
        and item.priority is KnowledgePriority.MANDATORY
        and _scope_matches(item, classification)
    )
    return order_knowledge_by_precedence(selected)


def serialized_mandatory_rule_item(
    rule: KnowledgeItem,
    section_order: int,
) -> SerializedMandatoryRuleItem:
    """Project one selected rule into its complete unchanged structured form."""

    return SerializedMandatoryRuleItem.model_construct(
        source_rule=rule,
        id=rule.id,
        kind=rule.kind,
        priority=rule.priority,
        status=rule.status,
        origin=rule.origin,
        scope=rule.scope,
        tags=rule.tags,
        valid_from=rule.valid_from,
        valid_until=rule.valid_until,
        content=rule.content,
        source=rule.source,
        section_order=section_order,
    )


def _scope_matches(item: KnowledgeItem, classification: TaskClassification) -> bool:
    return knowledge_scope_matches(item.scope, classification)


def knowledge_scope_matches(
    scope: KnowledgeScope,
    classification: TaskClassification,
) -> bool:
    """Match explicit knowledge scope without narrowing unresolved task dimensions."""

    return (
        _stack_scope_matches(scope.stack, classification.stack)
        and _module_scope_matches(scope.modules, classification.feature_module)
        and _artifact_scope_matches(scope.artifact_types, classification.artifact_target)
    )


def _stack_scope_matches(scope: tuple[str, ...], task_stack: TaskStack) -> bool:
    if not scope or task_stack in {TaskStack.MIXED, TaskStack.UNKNOWN}:
        return True
    return task_stack.value in scope


def _module_scope_matches(scope: tuple[str, ...], feature_module: str | None) -> bool:
    if not scope or feature_module is None:
        return True
    return feature_module in scope


def _artifact_scope_matches(
    scope: tuple[str, ...],
    artifact_target: TaskArtifactTarget,
) -> bool:
    if not scope or artifact_target is TaskArtifactTarget.UNKNOWN:
        return True
    suffix = f"_{artifact_target.value}"
    return any(value == artifact_target.value or value.endswith(suffix) for value in scope)
