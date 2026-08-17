"""Exact Phase 5 human-scoring-sheet JSON projection for one stored run."""

from __future__ import annotations

import json
from collections.abc import Mapping
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT
from smc.domain.user_prompt_only_trace import UserPromptOnlyTrace
from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)


class UserPromptOnlyHumanScoringSheetJsonIdentity(BaseModel):
    """Stable name and version of the editable scoring-sheet document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1 = (
    UserPromptOnlyHumanScoringSheetJsonIdentity(
        name="canonical_user_prompt_only_human_scoring_sheet_json",
        version=1,
    )
)


class UserPromptOnlyHumanRubricScores(BaseModel):
    """The six ordered version 1 human rubric values for one trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_understanding: int | None = Field(default=None, ge=0, le=4, strict=True)
    selected_files: int | None = Field(default=None, ge=0, le=4, strict=True)
    selected_patterns: int | None = Field(default=None, ge=0, le=4, strict=True)
    rule_compliance: int | None = Field(default=None, ge=0, le=4, strict=True)
    plan_feasibility: int | None = Field(default=None, ge=0, le=4, strict=True)
    risk_awareness: int | None = Field(default=None, ge=0, le=4, strict=True)


class UserPromptOnlyHumanScoringSheetJsonDocument(BaseModel):
    """Exact editable UTF-8 JSON text retaining its source stored trace set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_trace_set: InstanceOf[UserPromptOnlyTraceSet]
    serializer_identity: UserPromptOnlyHumanScoringSheetJsonIdentity
    media_type: str = Field(strict=True)
    encoding: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_document(self) -> UserPromptOnlyHumanScoringSheetJsonDocument:
        if self.serializer_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1:
            raise ValueError("human scoring sheet requires the supported serializer identity")
        if self.media_type != "application/json":
            raise ValueError("human scoring sheet requires the application/json media type")
        if self.encoding != "utf-8":
            raise ValueError("human scoring sheet requires UTF-8 encoding")
        if self.text != canonical_user_prompt_only_human_scoring_sheet_json_text(
            self.source_trace_set
        ):
            raise ValueError("human scoring sheet text must be the exact version 1 projection")
        return self


class UserPromptOnlyHumanScoringSheetProductionFormatIdentity(BaseModel):
    """Stable identity of closed scoring-sheet production evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_PRODUCTION_V1 = (
    UserPromptOnlyHumanScoringSheetProductionFormatIdentity(
        name="canonical_user_prompt_only_human_scoring_sheet_production",
        version=1,
    )
)


class UserPromptOnlyHumanScoringSheetProductionOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyHumanScoringSheetProductionFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"


class UserPromptOnlyHumanScoringSheetProductionFailure(BaseModel):
    """Closed evidence that a scoring-sheet lookup was refused before storage."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoringSheetProductionFormatIdentity
    outcome: UserPromptOnlyHumanScoringSheetProductionOutcome
    reason: UserPromptOnlyHumanScoringSheetProductionFailureReason
    run_id: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyHumanScoringSheetProductionFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_PRODUCTION_V1:
            raise ValueError("human scoring sheet failure requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoringSheetProductionOutcome.FAILED:
            raise ValueError("human scoring sheet failure requires the failed outcome")
        if self.reason is not UserPromptOnlyHumanScoringSheetProductionFailureReason.INVALID_RUN_ID:
            raise ValueError("human scoring sheet failure requires the invalid-run-ID reason")
        return self


def canonical_user_prompt_only_human_scoring_sheet_json_text(
    source: UserPromptOnlyTraceSet,
    *,
    task_scores: Mapping[str, UserPromptOnlyHumanRubricScores] | None = None,
) -> str:
    """Render the exact pretty-printed version 1 editable JSON document."""

    validate_canonical_user_prompt_only_trace_set(source)
    task_ids = tuple(trace.task_id for trace in source.traces)
    if task_scores is not None and set(task_scores) != set(task_ids):
        raise ValueError("human scoring sheet scores must cover stored task IDs exactly once")
    return (
        json.dumps(
            _canonical_scoring_sheet_projection(source, task_scores),
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=False,
            indent=2,
        )
        + "\n"
    )


def _canonical_scoring_sheet_projection(
    source: UserPromptOnlyTraceSet,
    task_scores: Mapping[str, UserPromptOnlyHumanRubricScores] | None,
) -> dict[str, object]:
    suite = source.source_observation_set.source_attempt_set.source_suite
    return {
        "format_identity": CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1.model_dump(
            mode="json"
        ),
        "run_id": source.run_id,
        "suite_id": suite.suite_id,
        "baseline_identity": "user_prompt_only",
        "model_checkpoint": QWEN38_27B_NVFP4_CHECKPOINT.model_dump(mode="json"),
        "task_scoring_items": [
            _canonical_task_scoring_item_projection(
                trace,
                UserPromptOnlyHumanRubricScores()
                if task_scores is None
                else task_scores[trace.task_id],
            )
            for trace in source.traces
        ],
    }


def _canonical_task_scoring_item_projection(
    trace: UserPromptOnlyTrace,
    scores: UserPromptOnlyHumanRubricScores,
) -> dict[str, object]:
    result = trace.source_attempt.invocation_result
    task = result.source_run_specification.source_preparation.source_preparation.selected_task
    return {
        "trace_identity": {"run_id": trace.run_id, "task_id": trace.task_id},
        "task": {
            "category": task.category.value,
            "prompt": task.prompt,
            "repository_version": task.repository_version,
            "expected_evidence": task.expected_evidence.model_dump(mode="json"),
        },
        "invocation_result": _canonical_invocation_result_projection(result),
        "scores": scores.model_dump(mode="json"),
    }


def _canonical_invocation_result_projection(
    result: UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure,
) -> dict[str, object]:
    if isinstance(result, UserPromptOnlyInvocationSuccess):
        return {"outcome": result.outcome.value, "output_text": result.output_text}
    return {"outcome": result.outcome.value, "reason": result.reason.value}
