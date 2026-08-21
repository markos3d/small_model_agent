"""Baseline-aware human scoring over immutable contextual trace documents."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_task import BenchmarkExpectedEvidence, BenchmarkTaskCategory
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationFailureReason,
    ContextualBaselineInvocationOutcome,
)
from smc.domain.contextual_baseline_trace_set_json import ContextualTraceSetDecodedEvidence
from smc.domain.contextual_baseline_trace_set_json_decoding import (
    ContextualTraceSetJsonDecodingSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
_CONTEXTUAL_BASELINES = {
    BenchmarkBaselineIdentity.AGENTS_MD,
    BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
    BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
}


class ContextualHumanScoringSheetIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1 = ContextualHumanScoringSheetIdentity(
    name="canonical_contextual_human_scoring_sheet_json", version=1
)


class ContextualHumanRubricScores(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_understanding: int | None = Field(default=None, ge=0, le=4, strict=True)
    selected_files: int | None = Field(default=None, ge=0, le=4, strict=True)
    selected_patterns: int | None = Field(default=None, ge=0, le=4, strict=True)
    rule_compliance: int | None = Field(default=None, ge=0, le=4, strict=True)
    plan_feasibility: int | None = Field(default=None, ge=0, le=4, strict=True)
    risk_awareness: int | None = Field(default=None, ge=0, le=4, strict=True)


class ContextualHumanScoringTraceIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    run_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    task_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)


class ContextualHumanScoringTaskEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    category: BenchmarkTaskCategory
    prompt: str = Field(min_length=1, strict=True)
    repository_version: str = Field(min_length=1, strict=True)
    expected_evidence: BenchmarkExpectedEvidence


class ContextualHumanScoringInvocationSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    outcome: Literal[ContextualBaselineInvocationOutcome.SUCCEEDED]
    output_text: str = Field(min_length=1, strict=True)


class ContextualHumanScoringInvocationFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    outcome: Literal[ContextualBaselineInvocationOutcome.FAILED]
    reason: ContextualBaselineInvocationFailureReason


type ContextualHumanScoringInvocationResult = (
    ContextualHumanScoringInvocationSuccess | ContextualHumanScoringInvocationFailure
)


class ContextualHumanScoringTaskItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    trace_identity: ContextualHumanScoringTraceIdentity
    task: ContextualHumanScoringTaskEvidence
    invocation_result: ContextualHumanScoringInvocationResult = Field(discriminator="outcome")
    scores: ContextualHumanRubricScores


class ContextualHumanScoringSheetDecodedDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScoringSheetIdentity
    run_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    suite_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    baseline_identity: BenchmarkBaselineIdentity
    model_checkpoint: ModelCheckpointIdentity
    task_scoring_items: tuple[ContextualHumanScoringTaskItem, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_document(self) -> ContextualHumanScoringSheetDecodedDocument:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1:
            raise ValueError("contextual human sheet requires its supported identity")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("contextual human sheet requires the immutable checkpoint")
        return self


class ContextualHumanScoringSheetJsonDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source_trace_document: InstanceOf[ContextualTraceSetJsonDecodingSuccess]
    serializer_identity: ContextualHumanScoringSheetIdentity
    media_type: str = Field(strict=True)
    encoding: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_document(self) -> ContextualHumanScoringSheetJsonDocument:
        if self.serializer_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1:
            raise ValueError("contextual human sheet requires its supported serializer")
        if self.media_type != "application/json" or self.encoding != "utf-8":
            raise ValueError("contextual human sheet requires application/json UTF-8")
        if self.text != canonical_contextual_human_scoring_sheet_json_text(
            self.source_trace_document.evidence
        ):
            raise ValueError("contextual human sheet text must be its exact projection")
        return self


class ContextualHumanScoringSheetJsonDecoderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_DECODER_V1 = (
    ContextualHumanScoringSheetJsonDecoderIdentity(
        name="canonical_contextual_human_scoring_sheet_json_decoder", version=1
    )
)


class ContextualHumanScoringSheetDecodingOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ContextualHumanScoringSheetDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    UNSUPPORTED_DOCUMENT_IDENTITY = "unsupported_document_identity"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class ContextualHumanScoringSheetDecodingSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: ContextualHumanScoringSheetJsonDecoderIdentity
    outcome: ContextualHumanScoringSheetDecodingOutcome
    document_bytes: bytes = Field(strict=True)
    document: ContextualHumanScoringSheetDecodedDocument

    @model_validator(mode="after")
    def validate_success(self) -> ContextualHumanScoringSheetDecodingSuccess:
        if self.decoder_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_DECODER_V1:
            raise ValueError("contextual human sheet decoding requires its supported identity")
        if self.outcome is not ContextualHumanScoringSheetDecodingOutcome.SUCCEEDED:
            raise ValueError("contextual human sheet decoding success requires succeeded")
        if self.document_bytes != canonical_decoded_contextual_human_scoring_sheet_bytes(
            self.document
        ):
            raise ValueError("decoded contextual human sheet requires exact canonical bytes")
        return self


class ContextualHumanScoringSheetDecodingFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: ContextualHumanScoringSheetJsonDecoderIdentity
    outcome: ContextualHumanScoringSheetDecodingOutcome
    reason: ContextualHumanScoringSheetDecodingFailureReason


type ContextualHumanScoringSheetDecodingResult = (
    ContextualHumanScoringSheetDecodingSuccess | ContextualHumanScoringSheetDecodingFailure
)


class ContextualHumanScoringSheetIngestionIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_INGESTION_V1 = (
    ContextualHumanScoringSheetIngestionIdentity(
        name="canonical_contextual_human_scoring_sheet_ingestion", version=1
    )
)


class ContextualHumanScoringSheetIngestionOutcome(StrEnum):
    FAILED = "failed"


class ContextualHumanScoringSheetIngestionFailureReason(StrEnum):
    BASELINE_MISMATCH = "baseline_mismatch"
    SOURCE_EVIDENCE_MISMATCH = "source_evidence_mismatch"
    INCOMPLETE_SCORES = "incomplete_scores"


class ContextualHumanScoringSheetIngestionFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScoringSheetIngestionIdentity
    outcome: ContextualHumanScoringSheetIngestionOutcome
    reason: ContextualHumanScoringSheetIngestionFailureReason
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualHumanScoringSheetIngestionFailure:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_INGESTION_V1:
            raise ValueError("contextual human ingestion requires its supported identity")
        if self.outcome is not ContextualHumanScoringSheetIngestionOutcome.FAILED:
            raise ValueError("contextual human ingestion failure requires failed")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        return self


class ContextualCompletedHumanRubricScores(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_understanding: int = Field(ge=0, le=4, strict=True)
    selected_files: int = Field(ge=0, le=4, strict=True)
    selected_patterns: int = Field(ge=0, le=4, strict=True)
    rule_compliance: int = Field(ge=0, le=4, strict=True)
    plan_feasibility: int = Field(ge=0, le=4, strict=True)
    risk_awareness: int = Field(ge=0, le=4, strict=True)


class ContextualTaskHumanScores(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    scores: ContextualCompletedHumanRubricScores


class ContextualCompletedHumanScoringSheetIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_V1 = (
    ContextualCompletedHumanScoringSheetIdentity(
        name="canonical_contextual_completed_human_scoring_sheet", version=1
    )
)


class ContextualCompletedHumanScoringSheet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualCompletedHumanScoringSheetIdentity
    baseline_identity: BenchmarkBaselineIdentity
    document_bytes: bytes = Field(strict=True)
    source_trace_document: InstanceOf[ContextualTraceSetJsonDecodingSuccess]
    task_scores: tuple[ContextualTaskHumanScores, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_sheet(self) -> ContextualCompletedHumanScoringSheet:
        if self.format_identity != CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_V1:
            raise ValueError("completed contextual human sheet requires its identity")
        source = self.source_trace_document.evidence
        if self.baseline_identity is not source.baseline_identity:
            raise ValueError("completed contextual human sheet requires baseline continuity")
        expected_ids = tuple(item.task_id for item in source.task_traces)
        if tuple(item.task_id for item in self.task_scores) != expected_ids:
            raise ValueError("completed contextual scores require canonical task order")
        scores = {
            item.task_id: ContextualHumanRubricScores.model_validate(item.scores.model_dump())
            for item in self.task_scores
        }
        expected = canonical_contextual_human_scoring_sheet_json_text(source, scores).encode()
        if self.document_bytes != expected:
            raise ValueError("completed contextual human sheet requires exact submitted bytes")
        return self


def validate_contextual_human_scoring_baseline(
    baseline: BenchmarkBaselineIdentity,
) -> None:
    if baseline not in _CONTEXTUAL_BASELINES:
        raise ValueError("contextual human scoring requires baseline B, C, or D")


def canonical_contextual_human_scoring_sheet_json_text(
    source: ContextualTraceSetDecodedEvidence,
    task_scores: dict[str, ContextualHumanRubricScores] | None = None,
) -> str:
    validate_contextual_human_scoring_baseline(source.baseline_identity)
    task_ids = tuple(item.task_id for item in source.task_traces)
    if task_scores is not None and set(task_scores) != set(task_ids):
        raise ValueError("contextual human scores must cover stored tasks exactly once")
    value = {
        "format_identity": CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1.model_dump(mode="json"),
        "run_id": source.run_id,
        "suite_id": source.source_suite.suite_id,
        "baseline_identity": source.baseline_identity.value,
        "model_checkpoint": QWEN38_27B_NVFP4_CHECKPOINT.model_dump(mode="json"),
        "task_scoring_items": [
            _task_projection(source, index, task_scores) for index in range(len(task_ids))
        ],
    }
    return json.dumps(value, ensure_ascii=True, allow_nan=False, indent=2) + "\n"


def canonical_decoded_contextual_human_scoring_sheet_bytes(
    document: ContextualHumanScoringSheetDecodedDocument,
) -> bytes:
    return (
        json.dumps(document.model_dump(mode="json"), ensure_ascii=True, indent=2) + "\n"
    ).encode()


def _task_projection(
    source: ContextualTraceSetDecodedEvidence,
    index: int,
    task_scores: dict[str, ContextualHumanRubricScores] | None,
) -> dict[str, object]:
    trace = source.task_traces[index]
    task = source.source_suite.tasks[index]
    invocation = trace.invocation_result
    invocation_value: dict[str, object] = {"outcome": invocation.outcome.value}
    if invocation.output_text is not None:
        invocation_value["output_text"] = invocation.output_text
    else:
        assert invocation.reason is not None
        invocation_value["reason"] = invocation.reason.value
    return {
        "trace_identity": {"run_id": source.run_id, "task_id": trace.task_id},
        "task": {
            "category": task.category.value,
            "prompt": task.prompt,
            "repository_version": task.repository_version,
            "expected_evidence": task.expected_evidence.model_dump(mode="json"),
        },
        "invocation_result": invocation_value,
        "scores": (
            ContextualHumanRubricScores() if task_scores is None else task_scores[trace.task_id]
        ).model_dump(mode="json"),
    }
