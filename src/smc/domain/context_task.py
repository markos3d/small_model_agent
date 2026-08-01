"""Closed contracts for the deterministic structured context task section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.context import SerializedContext
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import RepositoryContextInputBudgetSelection
from smc.domain.task_classification import TaskClassification


class ContextTaskSectionPlannerIdentity(BaseModel):
    """Stable name and version of one context task-section planner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CONTEXT_TASK_SECTION_PLANNER_V1 = ContextTaskSectionPlannerIdentity(
    name="context_task_section",
    version=1,
)


class ContextTaskSectionPlan(BaseModel):
    """Exact task text and existing classification over one serialized context."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_context: SerializedContext
    planner_identity: ContextTaskSectionPlannerIdentity
    section: ContextSectionIdentity
    task_text: str = Field(min_length=1, strict=True)
    classification: TaskClassification

    @field_validator("task_text")
    @classmethod
    def validate_task_text(cls, value: str) -> str:
        if value.strip() != value:
            raise ValueError("task text must not have surrounding whitespace")
        return value

    @model_validator(mode="after")
    def validate_plan(self) -> ContextTaskSectionPlan:
        if self.planner_identity != CONTEXT_TASK_SECTION_PLANNER_V1:
            raise ValueError("task-section plan requires the supported planner identity")
        if self.section is not ContextSectionIdentity.TASK:
            raise ValueError("task-section plan must use the task section identity")
        if self.classification != serialized_context_task_classification(self.source_context):
            raise ValueError("task-section plan must preserve the existing classification")
        return self


class ContextTaskSectionSerializerIdentity(BaseModel):
    """Stable name and version of one context task-section serializer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1 = ContextTaskSectionSerializerIdentity(
    name="canonical_context_task_section",
    version=1,
)


class SerializedContextTaskSection(BaseModel):
    """Canonical structured task section preserving its complete plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_task_section_plan: ContextTaskSectionPlan
    serializer_identity: ContextTaskSectionSerializerIdentity
    section: ContextSectionIdentity
    task_text: str = Field(min_length=1, strict=True)
    classification: TaskClassification

    @model_validator(mode="after")
    def validate_section(self) -> SerializedContextTaskSection:
        if self.serializer_identity != CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1:
            raise ValueError("task section requires the supported serializer identity")
        if self.section is not ContextSectionIdentity.TASK:
            raise ValueError("serialized task section must use the task section identity")
        source = self.source_task_section_plan
        if self.task_text != source.task_text or self.classification != source.classification:
            raise ValueError("serialized task section must preserve its plan unchanged")
        return self


def serialized_context_task_classification(context: SerializedContext) -> TaskClassification:
    """Return the exact classification already retained by a serialized context."""

    output_contract = context.output_contract_section
    warnings = output_contract.source_output_contract_plan.source_repository_warnings_section
    evidence = warnings.source_warnings_plan.source_repository_evidence_section
    handoff = evidence.source_excerpt_plan.source_representation_plan.source_handoff
    selection = handoff.repository_context_input_result
    if not isinstance(selection, RepositoryContextInputBudgetSelection):
        raise ValueError("serialized context requires a successful repository input selection")
    plan = selection.source_accounting.source_estimated_inputs.source_loaded_inputs.source_plan
    return plan.source_selection.source_explanation.trace.classification


def serialized_context_task_section(
    plan: ContextTaskSectionPlan,
) -> SerializedContextTaskSection:
    """Project one task-section plan into its unchanged serialized form."""

    return SerializedContextTaskSection.model_construct(
        source_task_section_plan=plan,
        serializer_identity=CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
        section=plan.section,
        task_text=plan.task_text,
        classification=plan.classification,
    )
