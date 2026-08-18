"""Closed result contract for loading one completed human scoring sheet file."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyHumanScoringSheetJsonDecodingResult,
)


class UserPromptOnlyCompletedHumanScoringSheetJsonLoaderIdentity(BaseModel):
    """Stable name and version of the explicit-path completed-sheet loader."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1 = (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoaderIdentity(
        name="canonical_user_prompt_only_completed_human_scoring_sheet_json_loader",
        version=1,
    )
)
CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES = 64 * 1024 * 1024


class UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason(StrEnum):
    MISSING_FILE = "missing_file"
    NON_REGULAR_FILE = "non_regular_file"
    INACCESSIBLE_FILE = "inaccessible_file"
    CHANGED_DURING_READ = "changed_during_read"
    FILE_TOO_LARGE = "file_too_large"


class UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess(BaseModel):
    """One stable read retaining the existing sanitized decoder result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    loader_identity: UserPromptOnlyCompletedHumanScoringSheetJsonLoaderIdentity
    outcome: UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome
    source_path: InstanceOf[Path]
    maximum_size_bytes: int = Field(gt=0, strict=True)
    decoding_result: UserPromptOnlyHumanScoringSheetJsonDecodingResult

    @model_validator(mode="after")
    def validate_success(self) -> UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess:
        _validate_common(
            self.loader_identity,
            self.outcome,
            self.source_path,
            self.maximum_size_bytes,
            UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.SUCCEEDED,
        )
        if (
            hasattr(self.decoding_result, "document_bytes")
            and len(self.decoding_result.document_bytes) > self.maximum_size_bytes
        ):
            raise ValueError("completed human scoring sheet exceeds the loader size limit")
        return self


class UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure(BaseModel):
    """Sanitized filesystem failure without submitted scoring-sheet bytes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    loader_identity: UserPromptOnlyCompletedHumanScoringSheetJsonLoaderIdentity
    outcome: UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome
    reason: UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason
    source_path: InstanceOf[Path]
    maximum_size_bytes: int = Field(gt=0, strict=True)
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure:
        _validate_common(
            self.loader_identity,
            self.outcome,
            self.source_path,
            self.maximum_size_bytes,
            UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.FAILED,
        )
        if (
            self.reason
            is UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.FILE_TOO_LARGE
            and (
                self.observed_size_bytes is None
                or self.observed_size_bytes <= self.maximum_size_bytes
            )
        ):
            raise ValueError("oversized completed human scoring sheet requires its observed size")
        return self


type UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult = (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess
    | UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure
)


def _validate_common(
    loader_identity: UserPromptOnlyCompletedHumanScoringSheetJsonLoaderIdentity,
    outcome: UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome,
    source_path: Path,
    maximum_size_bytes: int,
    expected_outcome: UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome,
) -> None:
    if loader_identity != CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1:
        raise ValueError("completed human scoring sheet loading requires its supported identity")
    if outcome is not expected_outcome:
        raise ValueError(f"completed human scoring sheet load requires {expected_outcome.value}")
    if not source_path.is_absolute():
        raise ValueError("completed human scoring sheet loading requires an absolute source path")
    if (
        maximum_size_bytes
        != CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
    ):
        raise ValueError("completed human scoring sheet loading requires its supported size limit")
