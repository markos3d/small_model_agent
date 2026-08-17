"""Closed fail-closed evidence for refused user-prompt-only suite execution."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class UserPromptOnlySuiteExecutionFormatIdentity(BaseModel):
    """Stable name and version of the suite-execution failure contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1 = UserPromptOnlySuiteExecutionFormatIdentity(
    name="canonical_user_prompt_only_suite_execution",
    version=1,
)


class UserPromptOnlySuiteExecutionOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlySuiteExecutionFailureReason(StrEnum):
    MISSING_INVOCATION_EVIDENCE = "missing_invocation_evidence"
    INCOMPATIBLE_INVOCATION_EVIDENCE = "incompatible_invocation_evidence"


class UserPromptOnlySuiteExecutionFailure(BaseModel):
    """Closed sanitized evidence that one suite task broke the execution chain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlySuiteExecutionFormatIdentity
    outcome: UserPromptOnlySuiteExecutionOutcome
    reason: UserPromptOnlySuiteExecutionFailureReason
    task_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlySuiteExecutionFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1:
            raise ValueError("suite execution failure requires the supported format identity")
        if self.outcome is not UserPromptOnlySuiteExecutionOutcome.FAILED:
            raise ValueError("suite execution failure requires the failed outcome")
        if not isinstance(self.reason, UserPromptOnlySuiteExecutionFailureReason):
            raise ValueError("suite execution failure requires a closed reason")
        return self
