"""Compare two exact persisted human-score aggregations in ordered run roles."""

from __future__ import annotations

import re

from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregator,
)
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    UserPromptOnlyHumanScoreAggregation,
    UserPromptOnlyHumanScoreAggregationFailure,
)
from smc.domain.user_prompt_only_human_score_comparison import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_V1,
    UserPromptOnlyHumanCrossRubricComparison,
    UserPromptOnlyHumanRubricComparison,
    UserPromptOnlyHumanScoreComparison,
    UserPromptOnlyHumanScoreComparisonFailure,
    UserPromptOnlyHumanScoreComparisonFailureReason,
    UserPromptOnlyHumanScoreComparisonOutcome,
    UserPromptOnlyHumanScoreRatioDifference,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN

type UserPromptOnlyHumanScoreComparisonResult = (
    UserPromptOnlyHumanScoreComparison
    | UserPromptOnlyHumanScoreComparisonFailure
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
)


class UserPromptOnlyHumanScoreComparator:
    """Load ordered authoritative aggregations and emit their exact differences."""

    def __init__(self, aggregator: UserPromptOnlyHumanScoreAggregator) -> None:
        self._aggregator = aggregator

    def compare(
        self,
        reference_run_id: str,
        candidate_run_id: str,
    ) -> UserPromptOnlyHumanScoreComparisonResult:
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, reference_run_id) is None:
            return self._failure(
                reference_run_id,
                candidate_run_id,
                UserPromptOnlyHumanScoreComparisonFailureReason.INVALID_REFERENCE_RUN_ID,
            )
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, candidate_run_id) is None:
            return self._failure(
                reference_run_id,
                candidate_run_id,
                UserPromptOnlyHumanScoreComparisonFailureReason.INVALID_CANDIDATE_RUN_ID,
            )
        if reference_run_id == candidate_run_id:
            return self._failure(
                reference_run_id,
                candidate_run_id,
                UserPromptOnlyHumanScoreComparisonFailureReason.IDENTICAL_RUN_IDS,
            )

        reference = self._aggregator.aggregate(reference_run_id)
        if isinstance(reference, UserPromptOnlyHumanScoreAggregationFailure):
            raise RuntimeError("validated reference run ID produced an aggregation refusal")
        if not isinstance(reference, UserPromptOnlyHumanScoreAggregation):
            return reference

        candidate = self._aggregator.aggregate(candidate_run_id)
        if isinstance(candidate, UserPromptOnlyHumanScoreAggregationFailure):
            raise RuntimeError("validated candidate run ID produced an aggregation refusal")
        if not isinstance(candidate, UserPromptOnlyHumanScoreAggregation):
            return candidate

        reference_suite = _source_suite(reference)
        candidate_suite = _source_suite(candidate)
        if reference_suite != candidate_suite:
            return self._failure(
                reference_run_id,
                candidate_run_id,
                UserPromptOnlyHumanScoreComparisonFailureReason.INCOMPARABLE_SOURCE_SUITE,
            )

        rubric_comparisons = tuple(
            UserPromptOnlyHumanRubricComparison(
                rubric=reference_rubric.rubric,
                reference=reference_rubric,
                candidate=candidate_rubric,
                difference=UserPromptOnlyHumanScoreRatioDifference(
                    numerator=candidate_rubric.earned_score - reference_rubric.earned_score,
                    denominator=reference_rubric.possible_score,
                ),
            )
            for reference_rubric, candidate_rubric in zip(
                reference.rubric_aggregations,
                candidate.rubric_aggregations,
                strict=True,
            )
        )
        reference_cross = reference.cross_rubric_aggregation
        candidate_cross = candidate.cross_rubric_aggregation
        return UserPromptOnlyHumanScoreComparison(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_V1,
            reference_run_id=reference.run_id,
            candidate_run_id=candidate.run_id,
            suite_id=reference.suite_id,
            baseline_identity="user_prompt_only",
            model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
            task_count=reference.task_count,
            rubric_comparisons=rubric_comparisons,
            cross_rubric_comparison=UserPromptOnlyHumanCrossRubricComparison(
                reference=reference_cross,
                candidate=candidate_cross,
                difference=UserPromptOnlyHumanScoreRatioDifference(
                    numerator=candidate_cross.earned_score - reference_cross.earned_score,
                    denominator=reference_cross.possible_score,
                ),
            ),
            reference_aggregation=reference,
            candidate_aggregation=candidate,
        )

    @staticmethod
    def _failure(
        reference_run_id: str,
        candidate_run_id: str,
        reason: UserPromptOnlyHumanScoreComparisonFailureReason,
    ) -> UserPromptOnlyHumanScoreComparisonFailure:
        return UserPromptOnlyHumanScoreComparisonFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_V1,
            outcome=UserPromptOnlyHumanScoreComparisonOutcome.FAILED,
            reason=reason,
            reference_run_id=reference_run_id,
            candidate_run_id=candidate_run_id,
        )


def _source_suite(aggregation: UserPromptOnlyHumanScoreAggregation) -> BenchmarkSuite:
    completed = aggregation.source_completed_sheet
    return completed.source_trace_set.source_observation_set.source_attempt_set.source_suite
