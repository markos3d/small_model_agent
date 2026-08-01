"""Closed contract for deterministic mandatory-rule section planning."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.knowledge import (
    KnowledgeItem,
    KnowledgePriority,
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


def _scope_matches(item: KnowledgeItem, classification: TaskClassification) -> bool:
    scope = item.scope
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
