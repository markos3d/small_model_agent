"""Closed contract for one persisted human-only scoring report."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_task import BenchmarkTaskCategory
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanRubricScores,
    UserPromptOnlyCompletedHumanScoringSheet,
    UserPromptOnlyTaskHumanScores,
    validate_canonical_user_prompt_only_completed_human_scoring_sheet,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)


class UserPromptOnlyHumanScoringReportIdentity(BaseModel):
    """Stable name and version of one human-only scoring report."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_REPORT_V1 = UserPromptOnlyHumanScoringReportIdentity(
    name="canonical_user_prompt_only_human_scoring_report",
    version=1,
)


class UserPromptOnlyHumanScoringReportTaskScore(BaseModel):
    """One canonical task category and its exact persisted human scores."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    category: BenchmarkTaskCategory
    source_task_scores: InstanceOf[UserPromptOnlyTaskHumanScores]

    @property
    def scores(self) -> UserPromptOnlyCompletedHumanRubricScores:
        """Expose the exact completed rubric retained by the source score record."""

        return self.source_task_scores.scores

    @model_validator(mode="after")
    def validate_task_score(self) -> UserPromptOnlyHumanScoringReportTaskScore:
        if self.task_id != self.source_task_scores.task_id:
            raise ValueError("human scoring report task ID must match its source score record")
        return self


class UserPromptOnlyHumanScoringReport(BaseModel):
    """One deterministic per-task projection of an authoritative completed sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoringReportIdentity
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    suite_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    baseline_identity: Literal["user_prompt_only"]
    model_checkpoint: ModelCheckpointIdentity
    source_completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]
    task_scores: tuple[UserPromptOnlyHumanScoringReportTaskScore, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_report(self) -> UserPromptOnlyHumanScoringReport:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_REPORT_V1:
            raise ValueError("human scoring report requires the supported identity")
        validate_canonical_user_prompt_only_completed_human_scoring_sheet(
            self.source_completed_sheet
        )
        trace_set = self.source_completed_sheet.source_trace_set
        suite = trace_set.source_observation_set.source_attempt_set.source_suite
        if self.run_id != trace_set.run_id or self.suite_id != suite.suite_id:
            raise ValueError("human scoring report identity must match its source evidence")
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("human scoring report requires the immutable model checkpoint")

        expected = tuple(
            (task, source_scores)
            for task, source_scores in zip(
                suite.tasks,
                self.source_completed_sheet.task_scores,
                strict=True,
            )
        )
        if len(self.task_scores) != len(expected):
            raise ValueError("human scoring report must contain every source task score")
        for report_score, (task, source_scores) in zip(
            self.task_scores,
            expected,
            strict=True,
        ):
            if (
                report_score.task_id != task.task_id
                or report_score.category is not task.category
                or report_score.source_task_scores is not source_scores
            ):
                raise ValueError("human scoring report must preserve canonical task score evidence")
        return self


class UserPromptOnlyHumanScoringReportOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyHumanScoringReportFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"


class UserPromptOnlyHumanScoringReportFailure(BaseModel):
    """Closed refusal of an invalid report run ID before storage access."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoringReportIdentity
    outcome: UserPromptOnlyHumanScoringReportOutcome
    reason: UserPromptOnlyHumanScoringReportFailureReason
    run_id: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyHumanScoringReportFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_REPORT_V1:
            raise ValueError("human scoring report failure requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoringReportOutcome.FAILED:
            raise ValueError("human scoring report failure requires the failed outcome")
        if self.reason is not UserPromptOnlyHumanScoringReportFailureReason.INVALID_RUN_ID:
            raise ValueError("human scoring report failure requires invalid_run_id")
        return self
