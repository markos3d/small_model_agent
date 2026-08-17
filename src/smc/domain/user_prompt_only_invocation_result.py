"""Closed Phase 5 result contract for one user-prompt-only invocation."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyRunSpecificationSuccess,
)


class UserPromptOnlyInvocationResultFormatIdentity(BaseModel):
    """Stable name and version of the invocation-result contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1 = UserPromptOnlyInvocationResultFormatIdentity(
    name="canonical_user_prompt_only_invocation_result",
    version=1,
)


class UserPromptOnlyInvocationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UserPromptOnlyInvocationFailureReason(StrEnum):
    RUNNER_EXCEPTION = "runner_exception"
    INCONSISTENT_RUN_SPECIFICATION = "inconsistent_run_specification"
    MISSING_OUTPUT = "missing_output"
    INVALID_OUTPUT = "invalid_output"
    EMPTY_OUTPUT = "empty_output"


class UserPromptOnlyInvocationSuccess(BaseModel):
    """Exact generated text retaining the complete run-specification chain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyInvocationResultFormatIdentity
    outcome: UserPromptOnlyInvocationOutcome
    source_run_specification: InstanceOf[UserPromptOnlyRunSpecificationSuccess]
    output_text: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_success(self) -> UserPromptOnlyInvocationSuccess:
        _validate_common(
            self.format_identity,
            self.outcome,
            UserPromptOnlyInvocationOutcome.SUCCEEDED,
        )
        return self


class UserPromptOnlyInvocationFailure(BaseModel):
    """Sanitized closed evidence that the runner did not produce valid text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyInvocationResultFormatIdentity
    outcome: UserPromptOnlyInvocationOutcome
    reason: UserPromptOnlyInvocationFailureReason
    source_run_specification: InstanceOf[UserPromptOnlyRunSpecificationSuccess]

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyInvocationFailure:
        _validate_common(
            self.format_identity,
            self.outcome,
            UserPromptOnlyInvocationOutcome.FAILED,
        )
        return self


def _validate_common(
    format_identity: UserPromptOnlyInvocationResultFormatIdentity,
    outcome: UserPromptOnlyInvocationOutcome,
    expected_outcome: UserPromptOnlyInvocationOutcome,
) -> None:
    if format_identity != CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1:
        raise ValueError("invocation result requires the supported format identity")
    if outcome is not expected_outcome:
        raise ValueError(f"invocation result requires the {expected_outcome.value} outcome")
