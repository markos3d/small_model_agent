"""Human-only report contract for one contextual completed scoring sheet."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_task import BenchmarkTaskCategory
from smc.domain.contextual_human_scoring_sheet import (
    ContextualCompletedHumanRubricScores,
    ContextualCompletedHumanScoringSheet,
    ContextualTaskHumanScores,
    validate_contextual_human_scoring_baseline,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class ContextualHumanScoringReportIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORING_REPORT_V1 = ContextualHumanScoringReportIdentity(
    name="canonical_contextual_human_scoring_report", version=1
)


class ContextualHumanScoringReportTaskScore(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    category: BenchmarkTaskCategory
    source_task_scores: InstanceOf[ContextualTaskHumanScores]

    @property
    def scores(self) -> ContextualCompletedHumanRubricScores:
        return self.source_task_scores.scores

    @model_validator(mode="after")
    def validate_task_score(self) -> ContextualHumanScoringReportTaskScore:
        if self.task_id != self.source_task_scores.task_id:
            raise ValueError("contextual report task ID must match its source score")
        return self


class ContextualHumanScoringReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScoringReportIdentity
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    suite_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    model_checkpoint: ModelCheckpointIdentity
    source_completed_sheet: InstanceOf[ContextualCompletedHumanScoringSheet]
    task_scores: tuple[ContextualHumanScoringReportTaskScore, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_report(self) -> ContextualHumanScoringReport:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_REPORT_V1:
            raise ValueError("contextual human report requires its supported identity")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        source = self.source_completed_sheet
        evidence = source.source_trace_document.evidence
        if (
            source.baseline_identity is not self.baseline_identity
            or evidence.run_id != self.run_id
            or evidence.source_suite.suite_id != self.suite_id
        ):
            raise ValueError("contextual human report identity must match source evidence")
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("contextual human report requires the immutable checkpoint")
        expected = tuple(
            ContextualHumanScoringReportTaskScore(
                task_id=task.task_id,
                category=task.category,
                source_task_scores=source_score,
            )
            for task, source_score in zip(
                evidence.source_suite.tasks, source.task_scores, strict=True
            )
        )
        if len(self.task_scores) != len(expected):
            raise ValueError("contextual human report requires every source task score")
        for actual, canonical in zip(self.task_scores, expected, strict=True):
            if (
                actual.task_id != canonical.task_id
                or actual.category is not canonical.category
                or actual.source_task_scores is not canonical.source_task_scores
            ):
                raise ValueError("contextual human report must preserve canonical task evidence")
        return self


class ContextualHumanScoringReportOutcome(StrEnum):
    FAILED = "failed"


class ContextualHumanScoringReportFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"


class ContextualHumanScoringReportFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScoringReportIdentity
    outcome: ContextualHumanScoringReportOutcome
    reason: ContextualHumanScoringReportFailureReason
    baseline_identity: BenchmarkBaselineIdentity

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualHumanScoringReportFailure:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORING_REPORT_V1:
            raise ValueError("contextual human report failure requires its identity")
        if self.outcome is not ContextualHumanScoringReportOutcome.FAILED:
            raise ValueError("contextual human report failure requires failed")
        if self.reason is not ContextualHumanScoringReportFailureReason.INVALID_RUN_ID:
            raise ValueError("contextual human report failure requires invalid_run_id")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        return self
