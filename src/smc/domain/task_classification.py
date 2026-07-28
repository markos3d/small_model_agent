from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TaskStack(StrEnum):
    ANGULAR = "angular"
    SPRING = "spring"
    POSTGRESQL = "postgresql"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class TaskIntent(StrEnum):
    CREATE = "create"
    MODIFY = "modify"
    DEBUG = "debug"
    REFACTOR = "refactor"
    REVIEW = "review"
    EXPLAIN = "explain"
    UNKNOWN = "unknown"


class TaskArtifactTarget(StrEnum):
    COMPONENT = "component"
    SERVICE = "service"
    CONTROLLER = "controller"
    REPOSITORY = "repository"
    MIGRATION = "migration"
    UNKNOWN = "unknown"


class TaskRisk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TaskClassificationDimension(StrEnum):
    STACK = "stack"
    INTENT = "intent"
    ARTIFACT_TARGET = "artifact_target"
    FEATURE_MODULE = "feature_module"
    RISK = "risk"


class TaskClassificationReasonCode(StrEnum):
    STACK_KEYWORD_MATCH = "stack_keyword_match"
    STACK_ARTIFACT_TARGET_MATCH = "stack_artifact_target_match"
    STACK_MULTIPLE_MATCHES = "stack_multiple_matches"
    STACK_NO_MATCH = "stack_no_match"
    INTENT_KEYWORD_MATCH = "intent_keyword_match"
    INTENT_MULTIPLE_MATCHES = "intent_multiple_matches"
    INTENT_NO_MATCH = "intent_no_match"
    ARTIFACT_TARGET_KEYWORD_MATCH = "artifact_target_keyword_match"
    ARTIFACT_TARGET_MULTIPLE_MATCHES = "artifact_target_multiple_matches"
    ARTIFACT_TARGET_NO_MATCH = "artifact_target_no_match"
    FEATURE_MODULE_MATCH = "feature_module_match"
    FEATURE_MODULE_MULTIPLE_MATCHES = "feature_module_multiple_matches"
    FEATURE_MODULE_NO_CATALOG = "feature_module_no_catalog"
    FEATURE_MODULE_NO_MATCH = "feature_module_no_match"
    RISK_HIGH_INDICATOR = "risk_high_indicator"
    RISK_MIGRATION_TARGET = "risk_migration_target"
    RISK_CROSS_STACK = "risk_cross_stack"
    RISK_CHANGE_INTENT = "risk_change_intent"
    RISK_UNRESOLVED_INTENT = "risk_unresolved_intent"
    RISK_READ_ONLY_INTENT = "risk_read_only_intent"


_DIMENSION_ORDER = {
    dimension: position for position, dimension in enumerate(TaskClassificationDimension)
}

_REASON_DIMENSIONS = {
    TaskClassificationReasonCode.STACK_KEYWORD_MATCH: TaskClassificationDimension.STACK,
    TaskClassificationReasonCode.STACK_ARTIFACT_TARGET_MATCH: TaskClassificationDimension.STACK,
    TaskClassificationReasonCode.STACK_MULTIPLE_MATCHES: TaskClassificationDimension.STACK,
    TaskClassificationReasonCode.STACK_NO_MATCH: TaskClassificationDimension.STACK,
    TaskClassificationReasonCode.INTENT_KEYWORD_MATCH: TaskClassificationDimension.INTENT,
    TaskClassificationReasonCode.INTENT_MULTIPLE_MATCHES: TaskClassificationDimension.INTENT,
    TaskClassificationReasonCode.INTENT_NO_MATCH: TaskClassificationDimension.INTENT,
    TaskClassificationReasonCode.ARTIFACT_TARGET_KEYWORD_MATCH: (
        TaskClassificationDimension.ARTIFACT_TARGET
    ),
    TaskClassificationReasonCode.ARTIFACT_TARGET_MULTIPLE_MATCHES: (
        TaskClassificationDimension.ARTIFACT_TARGET
    ),
    TaskClassificationReasonCode.ARTIFACT_TARGET_NO_MATCH: (
        TaskClassificationDimension.ARTIFACT_TARGET
    ),
    TaskClassificationReasonCode.FEATURE_MODULE_MATCH: (TaskClassificationDimension.FEATURE_MODULE),
    TaskClassificationReasonCode.FEATURE_MODULE_MULTIPLE_MATCHES: (
        TaskClassificationDimension.FEATURE_MODULE
    ),
    TaskClassificationReasonCode.FEATURE_MODULE_NO_CATALOG: (
        TaskClassificationDimension.FEATURE_MODULE
    ),
    TaskClassificationReasonCode.FEATURE_MODULE_NO_MATCH: (
        TaskClassificationDimension.FEATURE_MODULE
    ),
    TaskClassificationReasonCode.RISK_HIGH_INDICATOR: TaskClassificationDimension.RISK,
    TaskClassificationReasonCode.RISK_MIGRATION_TARGET: TaskClassificationDimension.RISK,
    TaskClassificationReasonCode.RISK_CROSS_STACK: TaskClassificationDimension.RISK,
    TaskClassificationReasonCode.RISK_CHANGE_INTENT: TaskClassificationDimension.RISK,
    TaskClassificationReasonCode.RISK_UNRESOLVED_INTENT: TaskClassificationDimension.RISK,
    TaskClassificationReasonCode.RISK_READ_ONLY_INTENT: TaskClassificationDimension.RISK,
}


class TaskClassificationReason(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dimension: TaskClassificationDimension
    code: TaskClassificationReasonCode
    detail: str = Field(min_length=1)
    matched_terms: tuple[str, ...] = ()

    @field_validator("detail")
    @classmethod
    def validate_detail(cls, value: str) -> str:
        if value.strip() != value:
            raise ValueError("reason detail must not have surrounding whitespace")
        return value

    @field_validator("matched_terms")
    @classmethod
    def normalize_matched_terms(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(value.casefold() for value in values))
        if any(not value or value.strip() != value for value in normalized):
            raise ValueError("matched terms must be non-empty and have no surrounding whitespace")
        if len(set(normalized)) != len(normalized):
            raise ValueError("matched terms must not contain duplicates")
        return normalized

    @model_validator(mode="after")
    def validate_code_dimension(self) -> TaskClassificationReason:
        if _REASON_DIMENSIONS[self.code] is not self.dimension:
            raise ValueError(
                f"reason code {self.code.value} does not belong to {self.dimension.value}"
            )
        return self


class TaskClassification(BaseModel):
    """Immutable deterministic classification used as input to later retrieval slices."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stack: TaskStack
    intent: TaskIntent
    artifact_target: TaskArtifactTarget
    feature_module: str | None = Field(default=None, min_length=1)
    risk: TaskRisk
    reasons: tuple[TaskClassificationReason, ...] = Field(min_length=5)

    @field_validator("feature_module")
    @classmethod
    def validate_feature_module(cls, value: str | None) -> str | None:
        if value is not None and (value.strip() != value or value.casefold() != value):
            raise ValueError("feature module must be a normalized lowercase value")
        if value is not None and re.fullmatch(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*", value) is None:
            raise ValueError("feature module must be a symbolic identifier")
        return value

    @model_validator(mode="after")
    def validate_explanation(self) -> TaskClassification:
        if len(set(self.reasons)) != len(self.reasons):
            raise ValueError("task classification reasons must not contain duplicates")
        covered = {reason.dimension for reason in self.reasons}
        missing = [
            dimension.value for dimension in TaskClassificationDimension if dimension not in covered
        ]
        if missing:
            raise ValueError(
                "task classification requires reasons for every dimension: " + ", ".join(missing)
            )
        if self.reasons != tuple(sorted(self.reasons, key=task_classification_reason_sort_key)):
            raise ValueError("task classification reasons must use deterministic ordering")
        return self


def task_classification_reason_sort_key(
    reason: TaskClassificationReason,
) -> tuple[int, str, tuple[str, ...], str]:
    return (
        _DIMENSION_ORDER[reason.dimension],
        reason.code.value,
        reason.matched_terms,
        reason.detail,
    )
