"""Closed fail-closed evidence for refused user-prompt-only trace construction."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class UserPromptOnlyTraceConstructionFormatIdentity(BaseModel):
    """Stable name and version of the trace-construction failure contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1 = UserPromptOnlyTraceConstructionFormatIdentity(
    name="canonical_user_prompt_only_trace_construction",
    version=1,
)


class UserPromptOnlyTraceConstructionOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyTraceConstructionFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"
    NONCANONICAL_SOURCE_EVIDENCE = "noncanonical_source_evidence"
    DISCONNECTED_OBSERVATION = "disconnected_observation"


class UserPromptOnlyTraceConstructionFailure(BaseModel):
    """Closed sanitized evidence that one trace construction was refused."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceConstructionFormatIdentity
    outcome: UserPromptOnlyTraceConstructionOutcome
    reason: UserPromptOnlyTraceConstructionFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyTraceConstructionFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1:
            raise ValueError("trace construction failure requires the supported format identity")
        if self.outcome is not UserPromptOnlyTraceConstructionOutcome.FAILED:
            raise ValueError("trace construction failure requires the failed outcome")
        if not isinstance(self.reason, UserPromptOnlyTraceConstructionFailureReason):
            raise ValueError("trace construction failure requires a closed reason")
        return self
