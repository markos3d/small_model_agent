"""Closed stable-file loading evidence for contextual completed sheets."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.contextual_human_scoring_sheet import ContextualHumanScoringSheetDecodingResult


class ContextualHumanScoringSheetLoaderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_LOADER_V1 = ContextualHumanScoringSheetLoaderIdentity(
    name="canonical_contextual_human_scoring_sheet_json_loader", version=1
)
CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES = 64 * 1024 * 1024


class ContextualHumanScoringSheetLoadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ContextualHumanScoringSheetLoadFailureReason(StrEnum):
    MISSING_FILE = "missing_file"
    NON_REGULAR_FILE = "non_regular_file"
    INACCESSIBLE_FILE = "inaccessible_file"
    CHANGED_DURING_READ = "changed_during_read"
    FILE_TOO_LARGE = "file_too_large"


class ContextualHumanScoringSheetLoadSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    loader_identity: ContextualHumanScoringSheetLoaderIdentity
    outcome: ContextualHumanScoringSheetLoadOutcome
    source_path: InstanceOf[Path]
    maximum_size_bytes: int = Field(gt=0, strict=True)
    decoding_result: ContextualHumanScoringSheetDecodingResult

    @model_validator(mode="after")
    def validate_result(self) -> ContextualHumanScoringSheetLoadSuccess:
        _validate_common(self.loader_identity, self.source_path, self.maximum_size_bytes)
        if self.outcome is not ContextualHumanScoringSheetLoadOutcome.SUCCEEDED:
            raise ValueError("contextual human sheet load success requires succeeded")
        return self


class ContextualHumanScoringSheetLoadFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    loader_identity: ContextualHumanScoringSheetLoaderIdentity
    outcome: ContextualHumanScoringSheetLoadOutcome
    reason: ContextualHumanScoringSheetLoadFailureReason
    source_path: InstanceOf[Path]
    maximum_size_bytes: int = Field(gt=0, strict=True)
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_result(self) -> ContextualHumanScoringSheetLoadFailure:
        _validate_common(self.loader_identity, self.source_path, self.maximum_size_bytes)
        if self.outcome is not ContextualHumanScoringSheetLoadOutcome.FAILED:
            raise ValueError("contextual human sheet load failure requires failed")
        if self.reason is ContextualHumanScoringSheetLoadFailureReason.FILE_TOO_LARGE and (
            self.observed_size_bytes is None or self.observed_size_bytes <= self.maximum_size_bytes
        ):
            raise ValueError("oversized contextual human sheet requires observed size")
        return self


type ContextualHumanScoringSheetLoadResult = (
    ContextualHumanScoringSheetLoadSuccess | ContextualHumanScoringSheetLoadFailure
)


def _validate_common(
    identity: ContextualHumanScoringSheetLoaderIdentity,
    path: Path,
    maximum_size_bytes: int,
) -> None:
    if identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_LOADER_V1:
        raise ValueError("contextual human sheet loading requires its identity")
    if not path.is_absolute():
        raise ValueError("contextual human sheet loading requires absolute path evidence")
    if maximum_size_bytes != CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES:
        raise ValueError("contextual human sheet loading requires its size bound")
