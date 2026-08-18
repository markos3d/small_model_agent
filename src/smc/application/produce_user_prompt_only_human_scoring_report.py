"""Produce one human-only report from persisted completed scoring evidence."""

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
from smc.domain.user_prompt_only_human_scoring_report import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_REPORT_V1,
    UserPromptOnlyHumanScoringReport,
    UserPromptOnlyHumanScoringReportFailure,
    UserPromptOnlyHumanScoringReportFailureReason,
    UserPromptOnlyHumanScoringReportOutcome,
    UserPromptOnlyHumanScoringReportTaskScore,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN

type UserPromptOnlyHumanScoringReportProductionResult = (
    UserPromptOnlyHumanScoringReport
    | UserPromptOnlyHumanScoringReportFailure
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
)


class UserPromptOnlyHumanScoringReportProducer:
    """Validate one run ID, look up one completed sheet, and project its scores."""

    def __init__(
        self,
        storage: UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
    ) -> None:
        self._storage = storage

    def produce(self, run_id: str) -> UserPromptOnlyHumanScoringReportProductionResult:
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, run_id) is None:
            return UserPromptOnlyHumanScoringReportFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_REPORT_V1,
                outcome=UserPromptOnlyHumanScoringReportOutcome.FAILED,
                reason=UserPromptOnlyHumanScoringReportFailureReason.INVALID_RUN_ID,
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
        return UserPromptOnlyHumanScoringReport(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_REPORT_V1,
            run_id=trace_set.run_id,
            suite_id=suite.suite_id,
            baseline_identity="user_prompt_only",
            model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
            source_completed_sheet=completed,
            task_scores=tuple(
                UserPromptOnlyHumanScoringReportTaskScore(
                    task_id=task.task_id,
                    category=task.category,
                    source_task_scores=source_scores,
                )
                for task, source_scores in zip(
                    suite.tasks,
                    completed.task_scores,
                    strict=True,
                )
            ),
        )
