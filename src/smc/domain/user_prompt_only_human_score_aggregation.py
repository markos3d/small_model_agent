"""Closed contract for exact aggregation of one completed human scoring sheet."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
    validate_canonical_user_prompt_only_completed_human_scoring_sheet,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)


class UserPromptOnlyHumanScoreAggregationIdentity(BaseModel):
    """Stable name and version of exact human-score aggregation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_AGGREGATION_V1 = UserPromptOnlyHumanScoreAggregationIdentity(
    name="canonical_user_prompt_only_human_score_aggregation",
    version=1,
)


class UserPromptOnlyHumanRubric(StrEnum):
    """The six rubric identities in their accepted canonical order."""

    TASK_UNDERSTANDING = "task_understanding"
    SELECTED_FILES = "selected_files"
    SELECTED_PATTERNS = "selected_patterns"
    RULE_COMPLIANCE = "rule_compliance"
    PLAN_FEASIBILITY = "plan_feasibility"
    RISK_AWARENESS = "risk_awareness"


CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER = tuple(UserPromptOnlyHumanRubric)
_MAXIMUM_RUBRIC_SCORE = 4


class UserPromptOnlyHumanRubricAggregation(BaseModel):
    """One exact unreduced earned/possible pair for one rubric."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rubric: UserPromptOnlyHumanRubric
    earned_score: int = Field(ge=0, strict=True)
    possible_score: int = Field(gt=0, strict=True)


class UserPromptOnlyHumanCrossRubricAggregation(BaseModel):
    """One exact unreduced earned/possible pair across all six rubrics."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    earned_score: int = Field(ge=0, strict=True)
    possible_score: int = Field(gt=0, strict=True)


class UserPromptOnlyHumanScoreAggregation(BaseModel):
    """Exact suite-level score evidence retaining its authoritative completed sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoreAggregationIdentity
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    suite_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    baseline_identity: Literal["user_prompt_only"]
    model_checkpoint: ModelCheckpointIdentity
    task_count: int = Field(gt=0, strict=True)
    rubric_aggregations: tuple[UserPromptOnlyHumanRubricAggregation, ...] = Field(
        min_length=6,
        max_length=6,
    )
    cross_rubric_aggregation: UserPromptOnlyHumanCrossRubricAggregation
    source_completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_aggregation(self) -> UserPromptOnlyHumanScoreAggregation:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_AGGREGATION_V1:
            raise ValueError("human-score aggregation requires the supported identity")
        validate_canonical_user_prompt_only_completed_human_scoring_sheet(
            self.source_completed_sheet
        )
        trace_set = self.source_completed_sheet.source_trace_set
        suite = trace_set.source_observation_set.source_attempt_set.source_suite
        if self.run_id != trace_set.run_id or self.suite_id != suite.suite_id:
            raise ValueError("human-score aggregation identity must match its source evidence")
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("human-score aggregation requires the immutable model checkpoint")
        if self.task_count != len(self.source_completed_sheet.task_scores):
            raise ValueError("human-score aggregation task count must match its source evidence")

        possible_score = _MAXIMUM_RUBRIC_SCORE * self.task_count
        expected_rubrics = tuple(
            UserPromptOnlyHumanRubricAggregation(
                rubric=rubric,
                earned_score=sum(
                    getattr(task_score.scores, rubric.value)
                    for task_score in self.source_completed_sheet.task_scores
                ),
                possible_score=possible_score,
            )
            for rubric in CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER
        )
        if self.rubric_aggregations != expected_rubrics:
            raise ValueError(
                "human-score rubric aggregations must equal the canonical exact source sums"
            )

        expected_cross_rubric = UserPromptOnlyHumanCrossRubricAggregation(
            earned_score=sum(item.earned_score for item in expected_rubrics),
            possible_score=sum(item.possible_score for item in expected_rubrics),
        )
        if self.cross_rubric_aggregation != expected_cross_rubric:
            raise ValueError("cross-rubric aggregation must equal the exact canonical rubric sums")
        return self


class UserPromptOnlyHumanScoreAggregationOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyHumanScoreAggregationFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"


class UserPromptOnlyHumanScoreAggregationFailure(BaseModel):
    """Closed refusal of an invalid aggregation run ID before storage access."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoreAggregationIdentity
    outcome: UserPromptOnlyHumanScoreAggregationOutcome
    reason: UserPromptOnlyHumanScoreAggregationFailureReason
    run_id: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyHumanScoreAggregationFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_AGGREGATION_V1:
            raise ValueError("human-score aggregation failure requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoreAggregationOutcome.FAILED:
            raise ValueError("human-score aggregation failure requires the failed outcome")
        if self.reason is not UserPromptOnlyHumanScoreAggregationFailureReason.INVALID_RUN_ID:
            raise ValueError("human-score aggregation failure requires invalid_run_id")
        return self
