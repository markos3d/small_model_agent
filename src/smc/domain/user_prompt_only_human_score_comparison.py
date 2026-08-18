"""Closed contract for exact comparison of two persisted human-score aggregations."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.user_prompt_only_human_score_aggregation import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER,
    UserPromptOnlyHumanCrossRubricAggregation,
    UserPromptOnlyHumanRubric,
    UserPromptOnlyHumanRubricAggregation,
    UserPromptOnlyHumanScoreAggregation,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN


class UserPromptOnlyHumanScoreComparisonIdentity(BaseModel):
    """Stable name and version of exact human-score comparison."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_V1 = UserPromptOnlyHumanScoreComparisonIdentity(
    name="canonical_user_prompt_only_human_score_comparison",
    version=1,
)


class UserPromptOnlyHumanScoreRatioDifference(BaseModel):
    """One exact signed numerator over an unreduced positive denominator."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    numerator: int = Field(strict=True)
    denominator: int = Field(gt=0, strict=True)


class UserPromptOnlyHumanRubricComparison(BaseModel):
    """Both exact source rubric ratios and their candidate-minus-reference difference."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rubric: UserPromptOnlyHumanRubric
    reference: InstanceOf[UserPromptOnlyHumanRubricAggregation]
    candidate: InstanceOf[UserPromptOnlyHumanRubricAggregation]
    difference: UserPromptOnlyHumanScoreRatioDifference

    @model_validator(mode="after")
    def validate_difference(self) -> UserPromptOnlyHumanRubricComparison:
        if self.reference.rubric != self.rubric or self.candidate.rubric != self.rubric:
            raise ValueError("human-score rubric comparison sources must match its rubric")
        if self.reference.possible_score != self.candidate.possible_score:
            raise ValueError("human-score rubric comparison requires equal possible scores")
        expected = UserPromptOnlyHumanScoreRatioDifference(
            numerator=self.candidate.earned_score - self.reference.earned_score,
            denominator=self.reference.possible_score,
        )
        if self.difference != expected:
            raise ValueError("human-score rubric difference must match its exact source ratios")
        return self


class UserPromptOnlyHumanCrossRubricComparison(BaseModel):
    """Both exact cross-rubric ratios and their candidate-minus-reference difference."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reference: InstanceOf[UserPromptOnlyHumanCrossRubricAggregation]
    candidate: InstanceOf[UserPromptOnlyHumanCrossRubricAggregation]
    difference: UserPromptOnlyHumanScoreRatioDifference

    @model_validator(mode="after")
    def validate_difference(self) -> UserPromptOnlyHumanCrossRubricComparison:
        if self.reference.possible_score != self.candidate.possible_score:
            raise ValueError("human-score cross-rubric comparison requires equal possible scores")
        expected = UserPromptOnlyHumanScoreRatioDifference(
            numerator=self.candidate.earned_score - self.reference.earned_score,
            denominator=self.reference.possible_score,
        )
        if self.difference != expected:
            raise ValueError("cross-rubric difference must match its exact source ratios")
        return self


class UserPromptOnlyHumanScoreComparison(BaseModel):
    """Exact ordered run comparison retaining both authoritative aggregations."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoreComparisonIdentity
    reference_run_id: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
        strict=True,
    )
    candidate_run_id: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
        strict=True,
    )
    suite_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    baseline_identity: Literal["user_prompt_only"]
    model_checkpoint: ModelCheckpointIdentity
    task_count: int = Field(gt=0, strict=True)
    rubric_comparisons: tuple[UserPromptOnlyHumanRubricComparison, ...] = Field(
        min_length=6,
        max_length=6,
    )
    cross_rubric_comparison: UserPromptOnlyHumanCrossRubricComparison
    reference_aggregation: InstanceOf[UserPromptOnlyHumanScoreAggregation]
    candidate_aggregation: InstanceOf[UserPromptOnlyHumanScoreAggregation]

    @model_validator(mode="after")
    def validate_comparison(self) -> UserPromptOnlyHumanScoreComparison:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_V1:
            raise ValueError("human-score comparison requires the supported identity")
        if self.reference_run_id == self.candidate_run_id:
            raise ValueError("human-score comparison requires distinct ordered run IDs")
        if (
            self.reference_run_id != self.reference_aggregation.run_id
            or self.candidate_run_id != self.candidate_aggregation.run_id
        ):
            raise ValueError("human-score comparison run roles must match source aggregations")

        reference_suite = _source_suite(self.reference_aggregation)
        candidate_suite = _source_suite(self.candidate_aggregation)
        if reference_suite != candidate_suite:
            raise ValueError("human-score comparison requires the same complete source suite")
        if self.suite_id != reference_suite.suite_id:
            raise ValueError("human-score comparison suite ID must match source evidence")
        if self.baseline_identity != "user_prompt_only":
            raise ValueError("human-score comparison requires the user_prompt_only baseline")
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("human-score comparison requires the immutable model checkpoint")
        if (
            self.task_count != self.reference_aggregation.task_count
            or self.task_count != self.candidate_aggregation.task_count
        ):
            raise ValueError("human-score comparison task count must match both sources")

        expected_rubrics = tuple(
            UserPromptOnlyHumanRubricComparison(
                rubric=rubric,
                reference=reference,
                candidate=candidate,
                difference=UserPromptOnlyHumanScoreRatioDifference(
                    numerator=candidate.earned_score - reference.earned_score,
                    denominator=reference.possible_score,
                ),
            )
            for rubric, reference, candidate in zip(
                CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER,
                self.reference_aggregation.rubric_aggregations,
                self.candidate_aggregation.rubric_aggregations,
                strict=True,
            )
        )
        if tuple(item.rubric for item in self.rubric_comparisons) != (
            CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER
        ):
            raise ValueError("human-score comparisons must follow canonical rubric order")
        for supplied, expected in zip(self.rubric_comparisons, expected_rubrics, strict=True):
            if supplied.reference is not expected.reference or supplied.candidate is not (
                expected.candidate
            ):
                raise ValueError("human-score comparison must preserve source rubric objects")
            if supplied != expected:
                raise ValueError("human-score rubric comparisons must match exact sources")

        expected_cross = UserPromptOnlyHumanCrossRubricComparison(
            reference=self.reference_aggregation.cross_rubric_aggregation,
            candidate=self.candidate_aggregation.cross_rubric_aggregation,
            difference=UserPromptOnlyHumanScoreRatioDifference(
                numerator=(
                    self.candidate_aggregation.cross_rubric_aggregation.earned_score
                    - self.reference_aggregation.cross_rubric_aggregation.earned_score
                ),
                denominator=(self.reference_aggregation.cross_rubric_aggregation.possible_score),
            ),
        )
        if self.cross_rubric_comparison.reference is not expected_cross.reference or (
            self.cross_rubric_comparison.candidate is not expected_cross.candidate
        ):
            raise ValueError("human-score comparison must preserve cross-rubric source objects")
        if self.cross_rubric_comparison != expected_cross:
            raise ValueError("cross-rubric comparison must match exact sources")
        return self


class UserPromptOnlyHumanScoreComparisonOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyHumanScoreComparisonFailureReason(StrEnum):
    INVALID_REFERENCE_RUN_ID = "invalid_reference_run_id"
    INVALID_CANDIDATE_RUN_ID = "invalid_candidate_run_id"
    IDENTICAL_RUN_IDS = "identical_run_ids"
    INCOMPARABLE_SOURCE_SUITE = "incomparable_source_suite"


class UserPromptOnlyHumanScoreComparisonFailure(BaseModel):
    """Closed comparison refusal before any partial comparison is constructed."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoreComparisonIdentity
    outcome: UserPromptOnlyHumanScoreComparisonOutcome
    reason: UserPromptOnlyHumanScoreComparisonFailureReason
    reference_run_id: str = Field(strict=True)
    candidate_run_id: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyHumanScoreComparisonFailure:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_V1:
            raise ValueError("human-score comparison failure requires the supported identity")
        if self.outcome is not UserPromptOnlyHumanScoreComparisonOutcome.FAILED:
            raise ValueError("human-score comparison failure requires the failed outcome")
        reference_is_valid = (
            re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, self.reference_run_id) is not None
        )
        candidate_is_valid = (
            re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, self.candidate_run_id) is not None
        )
        if self.reason is UserPromptOnlyHumanScoreComparisonFailureReason.INVALID_REFERENCE_RUN_ID:
            if reference_is_valid:
                raise ValueError("invalid_reference_run_id requires an invalid reference run ID")
        elif (
            self.reason is UserPromptOnlyHumanScoreComparisonFailureReason.INVALID_CANDIDATE_RUN_ID
        ):
            if not reference_is_valid or candidate_is_valid:
                raise ValueError(
                    "invalid_candidate_run_id requires a valid reference and invalid candidate"
                )
        elif self.reason is UserPromptOnlyHumanScoreComparisonFailureReason.IDENTICAL_RUN_IDS:
            if (
                not reference_is_valid
                or not candidate_is_valid
                or (self.reference_run_id != self.candidate_run_id)
            ):
                raise ValueError("identical_run_ids requires equal valid run IDs")
        elif (
            not reference_is_valid
            or not candidate_is_valid
            or (self.reference_run_id == self.candidate_run_id)
        ):
            raise ValueError("incomparable_source_suite requires distinct valid run IDs")
        return self


def _source_suite(aggregation: UserPromptOnlyHumanScoreAggregation) -> BenchmarkSuite:
    completed = aggregation.source_completed_sheet
    return completed.source_trace_set.source_observation_set.source_attempt_set.source_suite
