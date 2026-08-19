"""Closed failures introduced only by contextual suite orchestration."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContextualBaselineSuiteExecutionFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_SUITE_EXECUTION_V1 = ContextualBaselineSuiteExecutionFormatIdentity(
    name="canonical_contextual_baseline_suite_execution", version=1
)


class ContextualBaselineSuiteExecutionOutcome(StrEnum):
    FAILED = "failed"


class ContextualBaselineSuiteExecutionFailureReason(StrEnum):
    MISSING_INVOCATION_EVIDENCE = "missing_invocation_evidence"
    INCOMPATIBLE_INVOCATION_EVIDENCE = "incompatible_invocation_evidence"


class ContextualBaselineSuiteExecutionFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineSuiteExecutionFormatIdentity
    outcome: ContextualBaselineSuiteExecutionOutcome
    reason: ContextualBaselineSuiteExecutionFailureReason
    task_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualBaselineSuiteExecutionFailure:
        if self.format_identity != CANONICAL_CONTEXTUAL_BASELINE_SUITE_EXECUTION_V1:
            raise ValueError("contextual suite execution requires the supported identity")
        if self.outcome is not ContextualBaselineSuiteExecutionOutcome.FAILED:
            raise ValueError("contextual suite execution evidence must be failed")
        return self
