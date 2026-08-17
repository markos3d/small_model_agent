"""Closed persistence-neutral results for user-prompt-only trace-set storage."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)


class UserPromptOnlyTraceStorageFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1 = UserPromptOnlyTraceStorageFormatIdentity(
    name="canonical_user_prompt_only_trace_storage",
    version=1,
)


class UserPromptOnlyTraceStorageOutcome(StrEnum):
    STORED = "stored"
    FOUND = "found"
    NOT_FOUND = "not_found"
    FAILED = "failed"


class UserPromptOnlyTraceStorageFailureReason(StrEnum):
    ALREADY_EXISTS = "already_exists"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    INVALID_STORED_EVIDENCE = "invalid_stored_evidence"


class UserPromptOnlyTraceSetStored(BaseModel):
    """Successful immutable write evidence preserving the supplied trace set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceStorageFormatIdentity
    outcome: UserPromptOnlyTraceStorageOutcome
    source_trace_set: InstanceOf[UserPromptOnlyTraceSet]

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyTraceSetStored:
        _validate_success(self.format_identity, self.outcome, self.source_trace_set, stored=True)
        return self


class UserPromptOnlyTraceSetFound(BaseModel):
    """Successful immutable lookup evidence preserving the loaded trace set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceStorageFormatIdentity
    outcome: UserPromptOnlyTraceStorageOutcome
    source_trace_set: InstanceOf[UserPromptOnlyTraceSet]

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyTraceSetFound:
        _validate_success(self.format_identity, self.outcome, self.source_trace_set, stored=False)
        return self


class UserPromptOnlyTraceSetNotFound(BaseModel):
    """Closed lookup absence evidence for one supplied suite-run ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceStorageFormatIdentity
    outcome: UserPromptOnlyTraceStorageOutcome
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyTraceSetNotFound:
        _validate_format(self.format_identity)
        if self.outcome is not UserPromptOnlyTraceStorageOutcome.NOT_FOUND:
            raise ValueError("trace storage absence requires the not_found outcome")
        return self


class UserPromptOnlyTraceStorageFailure(BaseModel):
    """Closed sanitized storage failure evidence for one suite-run ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceStorageFormatIdentity
    outcome: UserPromptOnlyTraceStorageOutcome
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    reason: UserPromptOnlyTraceStorageFailureReason

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyTraceStorageFailure:
        _validate_format(self.format_identity)
        if self.outcome is not UserPromptOnlyTraceStorageOutcome.FAILED:
            raise ValueError("trace storage failure requires the failed outcome")
        if not isinstance(self.reason, UserPromptOnlyTraceStorageFailureReason):
            raise ValueError("trace storage failure requires a closed reason")
        return self


type UserPromptOnlyTraceStoreResult = (
    UserPromptOnlyTraceSetStored | UserPromptOnlyTraceStorageFailure
)
type UserPromptOnlyTraceLookupResult = (
    UserPromptOnlyTraceSetFound | UserPromptOnlyTraceSetNotFound | UserPromptOnlyTraceStorageFailure
)


def _validate_format(format_identity: UserPromptOnlyTraceStorageFormatIdentity) -> None:
    if format_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1:
        raise ValueError("trace storage result requires the supported format identity")


def _validate_success(
    format_identity: UserPromptOnlyTraceStorageFormatIdentity,
    outcome: UserPromptOnlyTraceStorageOutcome,
    trace_set: UserPromptOnlyTraceSet,
    *,
    stored: bool,
) -> None:
    _validate_format(format_identity)
    expected = (
        UserPromptOnlyTraceStorageOutcome.STORED
        if stored
        else UserPromptOnlyTraceStorageOutcome.FOUND
    )
    if outcome is not expected:
        raise ValueError("trace storage result requires its canonical successful outcome")
    validate_canonical_user_prompt_only_trace_set(trace_set)
