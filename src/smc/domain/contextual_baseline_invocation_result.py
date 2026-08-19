"""Closed result contract for one contextual baseline invocation."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)


class ContextualBaselineInvocationResultFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1 = (
    ContextualBaselineInvocationResultFormatIdentity(
        name="canonical_contextual_baseline_invocation_result", version=1
    )
)


class ContextualBaselineInvocationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ContextualBaselineInvocationFailureReason(StrEnum):
    RUNNER_EXCEPTION = "runner_exception"
    INCONSISTENT_RUN_SPECIFICATION = "inconsistent_run_specification"
    MISSING_OUTPUT = "missing_output"
    INVALID_OUTPUT = "invalid_output"
    EMPTY_OUTPUT = "empty_output"


class ContextualBaselineInvocationSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineInvocationResultFormatIdentity
    outcome: ContextualBaselineInvocationOutcome
    source_run_specification: InstanceOf[ContextualBaselineRunSpecificationSuccess]
    output_text: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_success(self) -> ContextualBaselineInvocationSuccess:
        _validate_common(
            self.format_identity,
            self.outcome,
            ContextualBaselineInvocationOutcome.SUCCEEDED,
        )
        return self


class ContextualBaselineInvocationFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineInvocationResultFormatIdentity
    outcome: ContextualBaselineInvocationOutcome
    reason: ContextualBaselineInvocationFailureReason
    source_run_specification: InstanceOf[ContextualBaselineRunSpecificationSuccess]

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualBaselineInvocationFailure:
        _validate_common(
            self.format_identity,
            self.outcome,
            ContextualBaselineInvocationOutcome.FAILED,
        )
        return self


def _validate_common(
    identity: ContextualBaselineInvocationResultFormatIdentity,
    outcome: ContextualBaselineInvocationOutcome,
    expected: ContextualBaselineInvocationOutcome,
) -> None:
    if identity != CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1:
        raise ValueError("contextual invocation result requires the supported identity")
    if outcome is not expected:
        raise ValueError(f"contextual invocation result requires the {expected.value} outcome")
