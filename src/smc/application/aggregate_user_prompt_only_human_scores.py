"""Aggregate exact persisted human scores for one user-prompt-only run."""

from __future__ import annotations

import re

from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    GetUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER,
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_AGGREGATION_V1,
    UserPromptOnlyHumanCrossRubricAggregation,
    UserPromptOnlyHumanRubricAggregation,
    UserPromptOnlyHumanScoreAggregation,
    UserPromptOnlyHumanScoreAggregationFailure,
    UserPromptOnlyHumanScoreAggregationFailureReason,
    UserPromptOnlyHumanScoreAggregationOutcome,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN

type UserPromptOnlyHumanScoreAggregationResult = (
    UserPromptOnlyHumanScoreAggregation
    | UserPromptOnlyHumanScoreAggregationFailure
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
)


class UserPromptOnlyHumanScoreAggregator:
    """Look up one completed sheet and produce exact deterministic score sums."""

    def __init__(
        self,
        storage: UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
    ) -> None:
        self._storage = storage

    def aggregate(self, run_id: str) -> UserPromptOnlyHumanScoreAggregationResult:
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, run_id) is None:
            return UserPromptOnlyHumanScoreAggregationFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_AGGREGATION_V1,
                outcome=UserPromptOnlyHumanScoreAggregationOutcome.FAILED,
                reason=UserPromptOnlyHumanScoreAggregationFailureReason.INVALID_RUN_ID,
                run_id=run_id,
            )

        lookup = self._storage.get(
            GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=run_id)
        )
        if not isinstance(lookup, UserPromptOnlyCompletedHumanScoringSheetFound):
            return lookup

        completed = lookup.completed_sheet
        trace_set = completed.source_trace_set
        suite = trace_set.source_observation_set.source_attempt_set.source_suite
        task_count = len(completed.task_scores)
        possible_score = 4 * task_count
        rubric_aggregations = tuple(
            UserPromptOnlyHumanRubricAggregation(
                rubric=rubric,
                earned_score=sum(
                    getattr(task_score.scores, rubric.value) for task_score in completed.task_scores
                ),
                possible_score=possible_score,
            )
            for rubric in CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER
        )
        return UserPromptOnlyHumanScoreAggregation(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_AGGREGATION_V1,
            run_id=trace_set.run_id,
            suite_id=suite.suite_id,
            baseline_identity="user_prompt_only",
            model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
            task_count=task_count,
            rubric_aggregations=rubric_aggregations,
            cross_rubric_aggregation=UserPromptOnlyHumanCrossRubricAggregation(
                earned_score=sum(item.earned_score for item in rubric_aggregations),
                possible_score=sum(item.possible_score for item in rubric_aggregations),
            ),
            source_completed_sheet=completed,
        )
