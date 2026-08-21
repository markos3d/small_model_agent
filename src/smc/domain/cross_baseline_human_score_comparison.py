"""Exact comparison of human-score aggregations from distinct baseline namespaces."""

from __future__ import annotations

from enum import StrEnum
from typing import cast

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.contextual_human_score_aggregation import (
    ContextualHumanCrossRubricAggregation,
    ContextualHumanRubricAggregation,
    ContextualHumanScoreAggregation,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    UserPromptOnlyHumanCrossRubricAggregation,
    UserPromptOnlyHumanRubricAggregation,
    UserPromptOnlyHumanScoreAggregation,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"

type HumanScoreAggregationSource = (
    UserPromptOnlyHumanScoreAggregation | ContextualHumanScoreAggregation
)
type HumanRubricAggregationSource = (
    UserPromptOnlyHumanRubricAggregation | ContextualHumanRubricAggregation
)
type HumanCrossRubricAggregationSource = (
    UserPromptOnlyHumanCrossRubricAggregation | ContextualHumanCrossRubricAggregation
)


class CrossBaselineHumanScoreComparisonIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_V1 = CrossBaselineHumanScoreComparisonIdentity(
    name="canonical_cross_baseline_human_score_comparison", version=1
)


class CrossBaselineHumanScoreSourceCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)


class CrossBaselineHumanRubric(StrEnum):
    TASK_UNDERSTANDING = "task_understanding"
    SELECTED_FILES = "selected_files"
    SELECTED_PATTERNS = "selected_patterns"
    RULE_COMPLIANCE = "rule_compliance"
    PLAN_FEASIBILITY = "plan_feasibility"
    RISK_AWARENESS = "risk_awareness"


CANONICAL_CROSS_BASELINE_HUMAN_RUBRIC_ORDER = tuple(CrossBaselineHumanRubric)


class CrossBaselineHumanScoreRatioDifference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    numerator: int = Field(strict=True)
    denominator: int = Field(gt=0, strict=True)


class CrossBaselineHumanRubricComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    rubric: CrossBaselineHumanRubric
    reference: (
        InstanceOf[UserPromptOnlyHumanRubricAggregation]
        | InstanceOf[ContextualHumanRubricAggregation]
    )
    candidate: (
        InstanceOf[UserPromptOnlyHumanRubricAggregation]
        | InstanceOf[ContextualHumanRubricAggregation]
    )
    difference: CrossBaselineHumanScoreRatioDifference

    @model_validator(mode="after")
    def validate_comparison(self) -> CrossBaselineHumanRubricComparison:
        if self.reference.rubric.value != self.rubric.value:
            raise ValueError("reference rubric source must match the comparison rubric")
        if self.candidate.rubric.value != self.rubric.value:
            raise ValueError("candidate rubric source must match the comparison rubric")
        if self.reference.possible_score != self.candidate.possible_score:
            raise ValueError("cross-baseline rubric sources require equal denominators")
        expected = CrossBaselineHumanScoreRatioDifference(
            numerator=self.candidate.earned_score - self.reference.earned_score,
            denominator=self.reference.possible_score,
        )
        if self.difference != expected:
            raise ValueError("cross-baseline rubric difference must be exact")
        return self


class CrossBaselineHumanCrossRubricComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reference: (
        InstanceOf[UserPromptOnlyHumanCrossRubricAggregation]
        | InstanceOf[ContextualHumanCrossRubricAggregation]
    )
    candidate: (
        InstanceOf[UserPromptOnlyHumanCrossRubricAggregation]
        | InstanceOf[ContextualHumanCrossRubricAggregation]
    )
    difference: CrossBaselineHumanScoreRatioDifference

    @model_validator(mode="after")
    def validate_comparison(self) -> CrossBaselineHumanCrossRubricComparison:
        if self.reference.possible_score != self.candidate.possible_score:
            raise ValueError("cross-baseline cross-rubric sources require equal denominators")
        expected = CrossBaselineHumanScoreRatioDifference(
            numerator=self.candidate.earned_score - self.reference.earned_score,
            denominator=self.reference.possible_score,
        )
        if self.difference != expected:
            raise ValueError("cross-baseline cross-rubric difference must be exact")
        return self


class CrossBaselineHumanScoreComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: CrossBaselineHumanScoreComparisonIdentity
    reference_source: CrossBaselineHumanScoreSourceCoordinate
    candidate_source: CrossBaselineHumanScoreSourceCoordinate
    suite_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    model_checkpoint: ModelCheckpointIdentity
    task_count: int = Field(gt=0, strict=True)
    rubric_comparisons: tuple[CrossBaselineHumanRubricComparison, ...] = Field(
        min_length=6, max_length=6
    )
    cross_rubric_comparison: CrossBaselineHumanCrossRubricComparison
    reference_aggregation: (
        InstanceOf[UserPromptOnlyHumanScoreAggregation]
        | InstanceOf[ContextualHumanScoreAggregation]
    )
    candidate_aggregation: (
        InstanceOf[UserPromptOnlyHumanScoreAggregation]
        | InstanceOf[ContextualHumanScoreAggregation]
    )

    @model_validator(mode="after")
    def validate_comparison(self) -> CrossBaselineHumanScoreComparison:
        if self.format_identity != CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_V1:
            raise ValueError("cross-baseline comparison requires its supported identity")
        if self.reference_source.baseline_identity is self.candidate_source.baseline_identity:
            raise ValueError("cross-baseline comparison requires distinct baselines")
        _validate_source_binding(self.reference_source, self.reference_aggregation)
        _validate_source_binding(self.candidate_source, self.candidate_aggregation)
        reference_suite = source_suite(self.reference_aggregation)
        candidate_suite = source_suite(self.candidate_aggregation)
        if reference_suite != candidate_suite:
            raise ValueError("cross-baseline comparison requires the same complete suite")
        if self.suite_id != reference_suite.suite_id:
            raise ValueError("cross-baseline comparison suite ID must match source evidence")
        if (
            self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT
            or self.reference_aggregation.model_checkpoint != self.model_checkpoint
            or self.candidate_aggregation.model_checkpoint != self.model_checkpoint
        ):
            raise ValueError("cross-baseline comparison requires the immutable checkpoint")
        if (
            self.task_count != len(reference_suite.tasks)
            or self.task_count != self.reference_aggregation.task_count
            or self.task_count != self.candidate_aggregation.task_count
        ):
            raise ValueError("cross-baseline comparison task count must match both sources")
        reference_rubrics = cast(
            tuple[HumanRubricAggregationSource, ...],
            self.reference_aggregation.rubric_aggregations,
        )
        candidate_rubrics = cast(
            tuple[HumanRubricAggregationSource, ...],
            self.candidate_aggregation.rubric_aggregations,
        )
        expected = tuple(
            CrossBaselineHumanRubricComparison(
                rubric=rubric,
                reference=reference,
                candidate=candidate,
                difference=CrossBaselineHumanScoreRatioDifference(
                    numerator=candidate.earned_score - reference.earned_score,
                    denominator=reference.possible_score,
                ),
            )
            for rubric, reference, candidate in zip(
                CANONICAL_CROSS_BASELINE_HUMAN_RUBRIC_ORDER,
                reference_rubrics,
                candidate_rubrics,
                strict=True,
            )
        )
        if self.rubric_comparisons != expected:
            raise ValueError("cross-baseline rubric comparisons must preserve exact sources")
        reference_cross = self.reference_aggregation.cross_rubric_aggregation
        candidate_cross = self.candidate_aggregation.cross_rubric_aggregation
        expected_cross = CrossBaselineHumanCrossRubricComparison(
            reference=reference_cross,
            candidate=candidate_cross,
            difference=CrossBaselineHumanScoreRatioDifference(
                numerator=candidate_cross.earned_score - reference_cross.earned_score,
                denominator=reference_cross.possible_score,
            ),
        )
        if self.cross_rubric_comparison != expected_cross:
            raise ValueError("cross-baseline cross-rubric comparison must preserve sources")
        return self


class CrossBaselineHumanScoreComparisonOutcome(StrEnum):
    FAILED = "failed"


class CrossBaselineHumanScoreComparisonFailureReason(StrEnum):
    INVALID_REFERENCE_RUN_ID = "invalid_reference_run_id"
    INVALID_CANDIDATE_RUN_ID = "invalid_candidate_run_id"
    IDENTICAL_BASELINE_IDENTITIES = "identical_baseline_identities"
    INCOMPARABLE_SOURCE_EVIDENCE = "incomparable_source_evidence"


class CrossBaselineHumanScoreComparisonFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: CrossBaselineHumanScoreComparisonIdentity
    outcome: CrossBaselineHumanScoreComparisonOutcome
    reason: CrossBaselineHumanScoreComparisonFailureReason
    reference_baseline_identity: BenchmarkBaselineIdentity
    candidate_baseline_identity: BenchmarkBaselineIdentity

    @model_validator(mode="after")
    def validate_failure(self) -> CrossBaselineHumanScoreComparisonFailure:
        if self.format_identity != CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_V1:
            raise ValueError("cross-baseline comparison failure requires its identity")
        if self.outcome is not CrossBaselineHumanScoreComparisonOutcome.FAILED:
            raise ValueError("cross-baseline comparison failure requires failed")
        same = self.reference_baseline_identity is self.candidate_baseline_identity
        if (
            self.reason
            is CrossBaselineHumanScoreComparisonFailureReason.IDENTICAL_BASELINE_IDENTITIES
        ):
            if not same:
                raise ValueError("identical_baseline_identities requires equal baselines")
        elif same:
            raise ValueError("other cross-baseline failures require distinct baselines")
        return self


def source_suite(aggregation: HumanScoreAggregationSource) -> BenchmarkSuite:
    if isinstance(aggregation, UserPromptOnlyHumanScoreAggregation):
        completed = aggregation.source_completed_sheet
        return completed.source_trace_set.source_observation_set.source_attempt_set.source_suite
    contextual_completed = aggregation.source_completed_sheet
    return contextual_completed.source_trace_document.evidence.source_suite


def _validate_source_binding(
    coordinate: CrossBaselineHumanScoreSourceCoordinate,
    aggregation: HumanScoreAggregationSource,
) -> None:
    if coordinate.run_id != aggregation.run_id:
        raise ValueError("cross-baseline source run ID must match its aggregation")
    if coordinate.baseline_identity is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
        if not isinstance(aggregation, UserPromptOnlyHumanScoreAggregation):
            raise ValueError("user_prompt_only requires its unchanged aggregation source")
    elif (
        not isinstance(aggregation, ContextualHumanScoreAggregation)
        or aggregation.baseline_identity is not coordinate.baseline_identity
    ):
        raise ValueError("contextual source coordinate must match its aggregation")
