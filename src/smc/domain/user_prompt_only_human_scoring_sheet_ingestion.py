"""Closed contracts for exact completed human-scoring-sheet ingestion."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, field_validator, model_validator

from smc.domain.benchmark_task import BenchmarkExpectedEvidence, BenchmarkTaskCategory
from smc.domain.user_prompt_only_human_scoring_sheet import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
    UserPromptOnlyHumanRubricScores,
    UserPromptOnlyHumanScoringSheetJsonIdentity,
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
)
from smc.domain.user_prompt_only_run_specification import ModelCheckpointIdentity
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class UserPromptOnlyHumanScoringSheetTraceIdentity(BaseModel):
    """The editable trace key copied into one scoring item."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    task_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)


class UserPromptOnlyHumanScoringSheetTaskEvidence(BaseModel):
    """The exact task evidence copied into one scoring item."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    category: BenchmarkTaskCategory
    prompt: str = Field(min_length=1, strict=True)
    repository_version: str = Field(min_length=1, strict=True)
    expected_evidence: BenchmarkExpectedEvidence

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        if not value.strip() or value.strip() != value:
            raise ValueError("human scoring sheet task prompt must be non-blank and trimmed")
        return value

    @field_validator("repository_version")
    @classmethod
    def validate_repository_version(cls, value: str) -> str:
        if value.strip() != value or any(character.isspace() for character in value):
            raise ValueError("human scoring sheet repository version must contain no whitespace")
        return value


class UserPromptOnlyHumanScoringSheetInvocationSuccess(BaseModel):
    """The successful model result copied into one scoring item."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal[UserPromptOnlyInvocationOutcome.SUCCEEDED]
    output_text: str = Field(min_length=1, strict=True)


class UserPromptOnlyHumanScoringSheetInvocationFailure(BaseModel):
    """The sanitized failed model result copied into one scoring item."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal[UserPromptOnlyInvocationOutcome.FAILED]
    reason: UserPromptOnlyInvocationFailureReason


type UserPromptOnlyHumanScoringSheetInvocationResult = (
    UserPromptOnlyHumanScoringSheetInvocationSuccess
    | UserPromptOnlyHumanScoringSheetInvocationFailure
)


class UserPromptOnlyHumanScoringSheetTaskItem(BaseModel):
    """One editable rubric bound to one copied stored task trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_identity: UserPromptOnlyHumanScoringSheetTraceIdentity
    task: UserPromptOnlyHumanScoringSheetTaskEvidence
    invocation_result: UserPromptOnlyHumanScoringSheetInvocationResult = Field(
        discriminator="outcome"
    )
    scores: UserPromptOnlyHumanRubricScores


class UserPromptOnlyHumanScoringSheetDecodedDocument(BaseModel):
    """The exact closed version 1 editable-sheet value decoded from JSON."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoringSheetJsonIdentity
    run_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    suite_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    baseline_identity: Literal["user_prompt_only"]
    model_checkpoint: ModelCheckpointIdentity
    task_scoring_items: tuple[UserPromptOnlyHumanScoringSheetTaskItem, ...]

    @model_validator(mode="after")
    def validate_identity(self) -> UserPromptOnlyHumanScoringSheetDecodedDocument:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1:
            raise ValueError("human scoring sheet requires the supported document identity")
        return self


class UserPromptOnlyHumanScoringSheetJsonDecoderIdentity(BaseModel):
    """Stable identity of exact human-scoring-sheet JSON decoding."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_DECODER_V1 = (
    UserPromptOnlyHumanScoringSheetJsonDecoderIdentity(
        name="canonical_user_prompt_only_human_scoring_sheet_json_decoder",
        version=1,
    )
)


class UserPromptOnlyHumanScoringSheetJsonDecodingOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    UNSUPPORTED_DOCUMENT_IDENTITY = "unsupported_document_identity"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class UserPromptOnlyHumanScoringSheetJsonDecodingSuccess(BaseModel):
    """One canonical editable sheet retaining its exact submitted bytes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decoder_identity: UserPromptOnlyHumanScoringSheetJsonDecoderIdentity
    outcome: UserPromptOnlyHumanScoringSheetJsonDecodingOutcome
    document_bytes: bytes = Field(strict=True)
    document: UserPromptOnlyHumanScoringSheetDecodedDocument

    @model_validator(mode="after")
    def validate_success(self) -> UserPromptOnlyHumanScoringSheetJsonDecodingSuccess:
        if self.decoder_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_DECODER_V1:
            raise ValueError("human scoring sheet decoding requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoringSheetJsonDecodingOutcome.SUCCEEDED:
            raise ValueError("human scoring sheet decoding success requires succeeded")
        if self.document_bytes != canonical_decoded_human_scoring_sheet_json_bytes(self.document):
            raise ValueError("decoded human scoring sheet requires exact canonical bytes")
        return self


class UserPromptOnlyHumanScoringSheetJsonDecodingFailure(BaseModel):
    """Sanitized closed evidence for rejected scoring-sheet bytes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decoder_identity: UserPromptOnlyHumanScoringSheetJsonDecoderIdentity
    outcome: UserPromptOnlyHumanScoringSheetJsonDecodingOutcome
    reason: UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyHumanScoringSheetJsonDecodingFailure:
        if self.decoder_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_DECODER_V1:
            raise ValueError("human scoring sheet decoding requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoringSheetJsonDecodingOutcome.FAILED:
            raise ValueError("human scoring sheet decoding failure requires failed")
        return self


type UserPromptOnlyHumanScoringSheetJsonDecodingResult = (
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess
    | UserPromptOnlyHumanScoringSheetJsonDecodingFailure
)


class UserPromptOnlyCompletedHumanRubricScores(BaseModel):
    """All six required version 1 human rubric values for one task trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_understanding: int = Field(ge=0, le=4, strict=True)
    selected_files: int = Field(ge=0, le=4, strict=True)
    selected_patterns: int = Field(ge=0, le=4, strict=True)
    rule_compliance: int = Field(ge=0, le=4, strict=True)
    plan_feasibility: int = Field(ge=0, le=4, strict=True)
    risk_awareness: int = Field(ge=0, le=4, strict=True)


class UserPromptOnlyTaskHumanScores(BaseModel):
    """One stored task ID and its completed human rubric."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    scores: UserPromptOnlyCompletedHumanRubricScores


class UserPromptOnlyCompletedHumanScoringSheetIdentity(BaseModel):
    """Stable identity of one accepted completed human scoring sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_V1 = (
    UserPromptOnlyCompletedHumanScoringSheetIdentity(
        name="canonical_user_prompt_only_completed_human_scoring_sheet",
        version=1,
    )
)


class UserPromptOnlyCompletedHumanScoringSheet(BaseModel):
    """Accepted scores retaining exact bytes and authoritative stored evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyCompletedHumanScoringSheetIdentity
    document_bytes: bytes = Field(strict=True)
    source_trace_set: InstanceOf[UserPromptOnlyTraceSet]
    task_scores: tuple[UserPromptOnlyTaskHumanScores, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_completed_sheet(self) -> UserPromptOnlyCompletedHumanScoringSheet:
        validate_canonical_user_prompt_only_completed_human_scoring_sheet(self)
        return self


def validate_canonical_user_prompt_only_completed_human_scoring_sheet(
    sheet: UserPromptOnlyCompletedHumanScoringSheet,
) -> None:
    """Reject an accepted completed sheet whose closed invariants no longer hold."""

    if not isinstance(sheet, UserPromptOnlyCompletedHumanScoringSheet):
        raise TypeError("completed human scoring sheet requires its canonical type")
    if sheet.format_identity != CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_V1:
        raise ValueError("completed human scoring sheet requires the supported identity")
    expected_task_ids = tuple(trace.task_id for trace in sheet.source_trace_set.traces)
    if tuple(item.task_id for item in sheet.task_scores) != expected_task_ids:
        raise ValueError("completed human scores must follow canonical stored trace order")
    editable_scores = {
        item.task_id: UserPromptOnlyHumanRubricScores.model_validate(item.scores.model_dump())
        for item in sheet.task_scores
    }
    expected_bytes = canonical_user_prompt_only_human_scoring_sheet_json_text(
        sheet.source_trace_set,
        task_scores=editable_scores,
    ).encode("utf-8")
    if sheet.document_bytes != expected_bytes:
        raise ValueError("completed human scoring sheet requires exact submitted bytes")


class UserPromptOnlyHumanScoringSheetIngestionFormatIdentity(BaseModel):
    """Stable identity of closed semantic ingestion failures."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_INGESTION_V1 = (
    UserPromptOnlyHumanScoringSheetIngestionFormatIdentity(
        name="canonical_user_prompt_only_human_scoring_sheet_ingestion",
        version=1,
    )
)


class UserPromptOnlyHumanScoringSheetIngestionOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyHumanScoringSheetIngestionFailureReason(StrEnum):
    FOREIGN_TASK_BINDING = "foreign_task_binding"
    DUPLICATE_TASK_BINDING = "duplicate_task_binding"
    MISSING_TASK_BINDING = "missing_task_binding"
    REORDERED_TASK_BINDING = "reordered_task_binding"
    SOURCE_EVIDENCE_MISMATCH = "source_evidence_mismatch"
    INCOMPLETE_SCORES = "incomplete_scores"


class UserPromptOnlyHumanScoringSheetIngestionFailure(BaseModel):
    """Sanitized closed evidence for a rejected canonical sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoringSheetIngestionFormatIdentity
    outcome: UserPromptOnlyHumanScoringSheetIngestionOutcome
    reason: UserPromptOnlyHumanScoringSheetIngestionFailureReason
    run_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyHumanScoringSheetIngestionFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_INGESTION_V1:
            raise ValueError("human scoring sheet ingestion requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoringSheetIngestionOutcome.FAILED:
            raise ValueError("human scoring sheet ingestion failure requires failed")
        return self


def canonical_decoded_human_scoring_sheet_json_bytes(
    document: UserPromptOnlyHumanScoringSheetDecodedDocument,
) -> bytes:
    """Encode one decoded editable sheet with the exact ADR-0029 JSON rules."""

    return (
        json.dumps(
            document.model_dump(mode="json"),
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=False,
            indent=2,
        )
        + "\n"
    ).encode("utf-8")
