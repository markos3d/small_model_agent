"""Route to baseline-owned aggregators and compare their exact evidence."""

from __future__ import annotations

import re
from typing import cast

from smc.application.aggregate_contextual_human_scores import ContextualHumanScoreAggregator
from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregator,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_score_aggregation import (
    ContextualHumanScoreAggregation,
    ContextualHumanScoreAggregationFailure,
)
from smc.domain.contextual_human_scoring_storage import (
    ContextualCompletedHumanScoringSheetNotFound,
    ContextualHumanScoringStorageFailure,
)
from smc.domain.cross_baseline_human_score_comparison import (
    CANONICAL_CROSS_BASELINE_HUMAN_RUBRIC_ORDER,
    CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_V1,
    CrossBaselineHumanCrossRubricComparison,
    CrossBaselineHumanRubricComparison,
    CrossBaselineHumanScoreComparison,
    CrossBaselineHumanScoreComparisonFailure,
    CrossBaselineHumanScoreComparisonFailureReason,
    CrossBaselineHumanScoreComparisonOutcome,
    CrossBaselineHumanScoreRatioDifference,
    CrossBaselineHumanScoreSourceCoordinate,
    HumanRubricAggregationSource,
    HumanScoreAggregationSource,
    source_suite,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    UserPromptOnlyHumanScoreAggregation,
    UserPromptOnlyHumanScoreAggregationFailure,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN

type CrossBaselineHumanScoreComparisonResult = (
    CrossBaselineHumanScoreComparison
    | CrossBaselineHumanScoreComparisonFailure
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    | ContextualCompletedHumanScoringSheetNotFound
    | ContextualHumanScoringStorageFailure
)
type HumanScoreAggregationLookupResult = (
    HumanScoreAggregationSource
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    | ContextualCompletedHumanScoringSheetNotFound
    | ContextualHumanScoringStorageFailure
)


class CrossBaselineHumanScoreComparator:
    def __init__(
        self,
        user_prompt_only_aggregator: UserPromptOnlyHumanScoreAggregator,
        contextual_aggregator: ContextualHumanScoreAggregator,
    ) -> None:
        self._user_prompt_only = user_prompt_only_aggregator
        self._contextual = contextual_aggregator

    def compare(
        self,
        reference_baseline: BenchmarkBaselineIdentity,
        reference_run_id: str,
        candidate_baseline: BenchmarkBaselineIdentity,
        candidate_run_id: str,
    ) -> CrossBaselineHumanScoreComparisonResult:
        if reference_baseline is candidate_baseline:
            return self._failure(
                reference_baseline,
                candidate_baseline,
                CrossBaselineHumanScoreComparisonFailureReason.IDENTICAL_BASELINE_IDENTITIES,
            )
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, reference_run_id) is None:
            return self._failure(
                reference_baseline,
                candidate_baseline,
                CrossBaselineHumanScoreComparisonFailureReason.INVALID_REFERENCE_RUN_ID,
            )
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, candidate_run_id) is None:
            return self._failure(
                reference_baseline,
                candidate_baseline,
                CrossBaselineHumanScoreComparisonFailureReason.INVALID_CANDIDATE_RUN_ID,
            )
        reference = self._aggregate(reference_baseline, reference_run_id)
        if not isinstance(
            reference, (UserPromptOnlyHumanScoreAggregation, ContextualHumanScoreAggregation)
        ):
            return reference
        candidate = self._aggregate(candidate_baseline, candidate_run_id)
        if not isinstance(
            candidate, (UserPromptOnlyHumanScoreAggregation, ContextualHumanScoreAggregation)
        ):
            return candidate
        if not _comparable(reference, candidate):
            return self._failure(
                reference_baseline,
                candidate_baseline,
                CrossBaselineHumanScoreComparisonFailureReason.INCOMPARABLE_SOURCE_EVIDENCE,
            )
        reference_rubrics = cast(
            tuple[HumanRubricAggregationSource, ...], reference.rubric_aggregations
        )
        candidate_rubrics = cast(
            tuple[HumanRubricAggregationSource, ...], candidate.rubric_aggregations
        )
        rubric_comparisons = tuple(
            CrossBaselineHumanRubricComparison(
                rubric=rubric,
                reference=reference_rubric,
                candidate=candidate_rubric,
                difference=CrossBaselineHumanScoreRatioDifference(
                    numerator=candidate_rubric.earned_score - reference_rubric.earned_score,
                    denominator=reference_rubric.possible_score,
                ),
            )
            for rubric, reference_rubric, candidate_rubric in zip(
                CANONICAL_CROSS_BASELINE_HUMAN_RUBRIC_ORDER,
                reference_rubrics,
                candidate_rubrics,
                strict=True,
            )
        )
        reference_cross = reference.cross_rubric_aggregation
        candidate_cross = candidate.cross_rubric_aggregation
        return CrossBaselineHumanScoreComparison(
            format_identity=CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_V1,
            reference_source=CrossBaselineHumanScoreSourceCoordinate(
                baseline_identity=reference_baseline, run_id=reference_run_id
            ),
            candidate_source=CrossBaselineHumanScoreSourceCoordinate(
                baseline_identity=candidate_baseline, run_id=candidate_run_id
            ),
            suite_id=reference.suite_id,
            model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
            task_count=reference.task_count,
            rubric_comparisons=rubric_comparisons,
            cross_rubric_comparison=CrossBaselineHumanCrossRubricComparison(
                reference=reference_cross,
                candidate=candidate_cross,
                difference=CrossBaselineHumanScoreRatioDifference(
                    numerator=candidate_cross.earned_score - reference_cross.earned_score,
                    denominator=reference_cross.possible_score,
                ),
            ),
            reference_aggregation=reference,
            candidate_aggregation=candidate,
        )

    def _aggregate(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> HumanScoreAggregationLookupResult:
        if baseline is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
            user_result = self._user_prompt_only.aggregate(run_id)
            if isinstance(user_result, UserPromptOnlyHumanScoreAggregationFailure):
                raise RuntimeError("validated run ID produced user_prompt_only refusal")
            return user_result
        contextual_result = self._contextual.aggregate(baseline, run_id)
        if isinstance(contextual_result, ContextualHumanScoreAggregationFailure):
            raise RuntimeError("validated run ID produced contextual refusal")
        return contextual_result

    @staticmethod
    def _failure(
        reference_baseline: BenchmarkBaselineIdentity,
        candidate_baseline: BenchmarkBaselineIdentity,
        reason: CrossBaselineHumanScoreComparisonFailureReason,
    ) -> CrossBaselineHumanScoreComparisonFailure:
        return CrossBaselineHumanScoreComparisonFailure(
            format_identity=CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_V1,
            outcome=CrossBaselineHumanScoreComparisonOutcome.FAILED,
            reason=reason,
            reference_baseline_identity=reference_baseline,
            candidate_baseline_identity=candidate_baseline,
        )


def _comparable(
    reference: HumanScoreAggregationSource, candidate: HumanScoreAggregationSource
) -> bool:
    if source_suite(reference) != source_suite(candidate):
        return False
    if (
        reference.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT
        or candidate.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT
    ):
        return False
    if reference.task_count != candidate.task_count:
        return False
    if reference.task_count != len(source_suite(reference).tasks):
        return False
    if tuple(item.rubric.value for item in reference.rubric_aggregations) != tuple(
        item.value for item in CANONICAL_CROSS_BASELINE_HUMAN_RUBRIC_ORDER
    ):
        return False
    if tuple(item.rubric.value for item in candidate.rubric_aggregations) != tuple(
        item.value for item in CANONICAL_CROSS_BASELINE_HUMAN_RUBRIC_ORDER
    ):
        return False
    reference_rubrics = cast(
        tuple[HumanRubricAggregationSource, ...], reference.rubric_aggregations
    )
    candidate_rubrics = cast(
        tuple[HumanRubricAggregationSource, ...], candidate.rubric_aggregations
    )
    expected_rubric_denominator = 4 * reference.task_count
    if any(
        item.possible_score != expected_rubric_denominator
        for item in (*reference_rubrics, *candidate_rubrics)
    ):
        return False
    if any(
        left.possible_score != right.possible_score
        for left, right in zip(reference_rubrics, candidate_rubrics, strict=True)
    ):
        return False
    expected_cross_denominator = 24 * reference.task_count
    return (
        reference.cross_rubric_aggregation.possible_score == expected_cross_denominator
        and candidate.cross_rubric_aggregation.possible_score == expected_cross_denominator
    )
