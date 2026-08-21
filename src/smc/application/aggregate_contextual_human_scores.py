"""Aggregate exact scores from one stored contextual completed sheet."""

from __future__ import annotations

import re

from smc.application.store_contextual_human_scoring import (
    ContextualHumanScoringStorageCoordinator,
    GetContextualCompletedHumanScoringSheetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace import CONTEXTUAL_BASELINE_RUN_ID_PATTERN
from smc.domain.contextual_human_score_aggregation import (
    CANONICAL_CONTEXTUAL_HUMAN_RUBRIC_ORDER,
    CANONICAL_CONTEXTUAL_HUMAN_SCORE_AGGREGATION_V1,
    ContextualHumanCrossRubricAggregation,
    ContextualHumanRubricAggregation,
    ContextualHumanScoreAggregation,
    ContextualHumanScoreAggregationFailure,
    ContextualHumanScoreAggregationFailureReason,
    ContextualHumanScoreAggregationOutcome,
)
from smc.domain.contextual_human_scoring_sheet import validate_contextual_human_scoring_baseline
from smc.domain.contextual_human_scoring_storage import (
    ContextualCompletedHumanScoringSheetFound,
    ContextualCompletedHumanScoringSheetNotFound,
    ContextualHumanScoringStorageFailure,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT

type ContextualHumanScoreAggregationResult = (
    ContextualHumanScoreAggregation
    | ContextualHumanScoreAggregationFailure
    | ContextualCompletedHumanScoringSheetNotFound
    | ContextualHumanScoringStorageFailure
)


class ContextualHumanScoreAggregator:
    def __init__(self, storage: ContextualHumanScoringStorageCoordinator) -> None:
        self._storage = storage

    def aggregate(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> ContextualHumanScoreAggregationResult:
        validate_contextual_human_scoring_baseline(baseline)
        if re.fullmatch(CONTEXTUAL_BASELINE_RUN_ID_PATTERN, run_id) is None:
            return ContextualHumanScoreAggregationFailure(
                format_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORE_AGGREGATION_V1,
                outcome=ContextualHumanScoreAggregationOutcome.FAILED,
                reason=ContextualHumanScoreAggregationFailureReason.INVALID_RUN_ID,
                baseline_identity=baseline,
            )
        lookup = self._storage.get(
            GetContextualCompletedHumanScoringSheetRequest(
                baseline_identity=baseline, run_id=run_id
            )
        )
        if not isinstance(lookup, ContextualCompletedHumanScoringSheetFound):
            return lookup
        completed = lookup.completed_sheet
        evidence = completed.source_trace_document.evidence
        task_count = len(completed.task_scores)
        possible = 4 * task_count
        rubrics = tuple(
            ContextualHumanRubricAggregation(
                rubric=rubric,
                earned_score=sum(
                    getattr(task_score.scores, rubric.value) for task_score in completed.task_scores
                ),
                possible_score=possible,
            )
            for rubric in CANONICAL_CONTEXTUAL_HUMAN_RUBRIC_ORDER
        )
        return ContextualHumanScoreAggregation(
            format_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORE_AGGREGATION_V1,
            baseline_identity=baseline,
            run_id=evidence.run_id,
            suite_id=evidence.source_suite.suite_id,
            model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
            task_count=task_count,
            rubric_aggregations=rubrics,
            cross_rubric_aggregation=ContextualHumanCrossRubricAggregation(
                earned_score=sum(item.earned_score for item in rubrics),
                possible_score=sum(item.possible_score for item in rubrics),
            ),
            source_completed_sheet=completed,
        )
