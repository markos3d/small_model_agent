"""Closed results for immutable completed human-scoring-sheet storage."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
    validate_canonical_user_prompt_only_completed_human_scoring_sheet,
)


class UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity(BaseModel):
    """Stable name and version of completed-sheet storage evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1 = (
    UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity(
        name="canonical_user_prompt_only_completed_human_scoring_sheet_storage",
        version=1,
    )
)


class UserPromptOnlyCompletedHumanScoringSheetStorageOutcome(StrEnum):
    STORED = "stored"
    FOUND = "found"
    NOT_FOUND = "not_found"
    FAILED = "failed"


class UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason(StrEnum):
    ALREADY_EXISTS = "already_exists"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    INVALID_STORED_EVIDENCE = "invalid_stored_evidence"
    INVALID_SOURCE_EVIDENCE = "invalid_source_evidence"


class UserPromptOnlyCompletedHumanScoringSheetStored(BaseModel):
    """Successful immutable write preserving the exact supplied accepted sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity
    outcome: UserPromptOnlyCompletedHumanScoringSheetStorageOutcome
    completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyCompletedHumanScoringSheetStored:
        _validate_success(
            self.format_identity,
            self.outcome,
            self.completed_sheet,
            stored=True,
        )
        return self


class UserPromptOnlyCompletedHumanScoringSheetFound(BaseModel):
    """Successful immutable lookup retaining the reconstructed accepted sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity
    outcome: UserPromptOnlyCompletedHumanScoringSheetStorageOutcome
    completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyCompletedHumanScoringSheetFound:
        _validate_success(
            self.format_identity,
            self.outcome,
            self.completed_sheet,
            stored=False,
        )
        return self


class UserPromptOnlyCompletedHumanScoringSheetNotFound(BaseModel):
    """Closed absence evidence for one validated benchmark suite run ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity
    outcome: UserPromptOnlyCompletedHumanScoringSheetStorageOutcome
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyCompletedHumanScoringSheetNotFound:
        _validate_format(self.format_identity)
        if self.outcome is not UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.NOT_FOUND:
            raise ValueError("completed human scoring sheet absence requires not_found")
        return self


class UserPromptOnlyCompletedHumanScoringSheetStorageFailure(BaseModel):
    """Closed sanitized failure for one completed-sheet persistence operation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity
    outcome: UserPromptOnlyCompletedHumanScoringSheetStorageOutcome
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    reason: UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason

    @model_validator(mode="after")
    def validate_result(self) -> UserPromptOnlyCompletedHumanScoringSheetStorageFailure:
        _validate_format(self.format_identity)
        if self.outcome is not UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FAILED:
            raise ValueError("completed human scoring sheet failure requires failed")
        return self


type UserPromptOnlyCompletedHumanScoringSheetStoreResult = (
    UserPromptOnlyCompletedHumanScoringSheetStored
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
)
type UserPromptOnlyCompletedHumanScoringSheetLookupResult = (
    UserPromptOnlyCompletedHumanScoringSheetFound
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
)


def _validate_format(
    format_identity: UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity,
) -> None:
    if format_identity != CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1:
        raise ValueError("completed human scoring sheet storage requires its supported identity")


def _validate_success(
    format_identity: UserPromptOnlyCompletedHumanScoringSheetStorageFormatIdentity,
    outcome: UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
    completed_sheet: UserPromptOnlyCompletedHumanScoringSheet,
    *,
    stored: bool,
) -> None:
    _validate_format(format_identity)
    expected = (
        UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.STORED
        if stored
        else UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FOUND
    )
    if outcome is not expected:
        raise ValueError("completed human scoring sheet storage requires its success outcome")
    validate_canonical_user_prompt_only_completed_human_scoring_sheet(completed_sheet)
