"""Exact human-score aggregation for one contextual completed sheet."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import (
    ContextualCompletedHumanScoringSheet,
    validate_contextual_human_scoring_baseline,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class ContextualHumanScoreAggregationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORE_AGGREGATION_V1 = ContextualHumanScoreAggregationIdentity(
    name="canonical_contextual_human_score_aggregation", version=1
)


class ContextualHumanRubric(StrEnum):
    TASK_UNDERSTANDING = "task_understanding"
    SELECTED_FILES = "selected_files"
    SELECTED_PATTERNS = "selected_patterns"
    RULE_COMPLIANCE = "rule_compliance"
    PLAN_FEASIBILITY = "plan_feasibility"
    RISK_AWARENESS = "risk_awareness"


CANONICAL_CONTEXTUAL_HUMAN_RUBRIC_ORDER = tuple(ContextualHumanRubric)


class ContextualHumanRubricAggregation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    rubric: ContextualHumanRubric
    earned_score: int = Field(ge=0, strict=True)
    possible_score: int = Field(gt=0, strict=True)


class ContextualHumanCrossRubricAggregation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    earned_score: int = Field(ge=0, strict=True)
    possible_score: int = Field(gt=0, strict=True)


class ContextualHumanScoreAggregation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScoreAggregationIdentity
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    suite_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    model_checkpoint: ModelCheckpointIdentity
    task_count: int = Field(gt=0, strict=True)
    rubric_aggregations: tuple[ContextualHumanRubricAggregation, ...] = Field(
        min_length=6, max_length=6
    )
    cross_rubric_aggregation: ContextualHumanCrossRubricAggregation
    source_completed_sheet: InstanceOf[ContextualCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_aggregation(self) -> ContextualHumanScoreAggregation:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORE_AGGREGATION_V1:
            raise ValueError("contextual human aggregation requires its supported identity")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        source = self.source_completed_sheet
        evidence = source.source_trace_document.evidence
        if (
            source.baseline_identity is not self.baseline_identity
            or evidence.run_id != self.run_id
            or evidence.source_suite.suite_id != self.suite_id
        ):
            raise ValueError("contextual human aggregation identity must match source evidence")
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("contextual human aggregation requires the immutable checkpoint")
        if self.task_count != len(source.task_scores):
            raise ValueError("contextual human aggregation task count must match source")
        possible = 4 * self.task_count
        expected = tuple(
            ContextualHumanRubricAggregation(
                rubric=rubric,
                earned_score=sum(
                    getattr(task_score.scores, rubric.value) for task_score in source.task_scores
                ),
                possible_score=possible,
            )
            for rubric in CANONICAL_CONTEXTUAL_HUMAN_RUBRIC_ORDER
        )
        if self.rubric_aggregations != expected:
            raise ValueError("contextual rubric aggregations must equal exact source sums")
        expected_cross = ContextualHumanCrossRubricAggregation(
            earned_score=sum(item.earned_score for item in expected),
            possible_score=sum(item.possible_score for item in expected),
        )
        if self.cross_rubric_aggregation != expected_cross:
            raise ValueError("contextual cross-rubric aggregation must equal exact sums")
        return self


class ContextualHumanScoreAggregationOutcome(StrEnum):
    FAILED = "failed"


class ContextualHumanScoreAggregationFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"


class ContextualHumanScoreAggregationFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScoreAggregationIdentity
    outcome: ContextualHumanScoreAggregationOutcome
    reason: ContextualHumanScoreAggregationFailureReason
    baseline_identity: BenchmarkBaselineIdentity

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualHumanScoreAggregationFailure:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORE_AGGREGATION_V1:
            raise ValueError("contextual human aggregation failure requires its identity")
        if self.outcome is not ContextualHumanScoreAggregationOutcome.FAILED:
            raise ValueError("contextual human aggregation failure requires failed")
        if self.reason is not ContextualHumanScoreAggregationFailureReason.INVALID_RUN_ID:
            raise ValueError("contextual human aggregation failure requires invalid_run_id")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        return self
