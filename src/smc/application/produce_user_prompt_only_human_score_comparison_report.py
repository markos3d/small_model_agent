"""Produce a versioned report around one accepted exact human-score comparison."""

from __future__ import annotations

from smc.application.compare_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreComparator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
)
from smc.domain.user_prompt_only_human_score_comparison import (
    UserPromptOnlyHumanScoreComparison,
    UserPromptOnlyHumanScoreComparisonFailure,
)
from smc.domain.user_prompt_only_human_score_comparison_report import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1,
    UserPromptOnlyHumanScoreComparisonReport,
)

type UserPromptOnlyHumanScoreComparisonReportProductionResult = (
    UserPromptOnlyHumanScoreComparisonReport
    | UserPromptOnlyHumanScoreComparisonFailure
    | UserPromptOnlyCompletedHumanScoringSheetNotFound
    | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
)


class UserPromptOnlyHumanScoreComparisonReportProducer:
    """Call the accepted comparator once and report only its successful evidence."""

    def __init__(self, comparator: UserPromptOnlyHumanScoreComparator) -> None:
        self._comparator = comparator

    def produce(
        self,
        reference_run_id: str,
        candidate_run_id: str,
    ) -> UserPromptOnlyHumanScoreComparisonReportProductionResult:
        comparison = self._comparator.compare(reference_run_id, candidate_run_id)
        if not isinstance(comparison, UserPromptOnlyHumanScoreComparison):
            return comparison
        return UserPromptOnlyHumanScoreComparisonReport(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1,
            comparison=comparison,
        )
