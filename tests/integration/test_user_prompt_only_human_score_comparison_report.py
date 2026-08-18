from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregator,
)
from smc.application.compare_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreComparator,
)
from smc.application.produce_user_prompt_only_human_score_comparison_report import (
    UserPromptOnlyHumanScoreComparisonReportProducer,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_score_comparison_report import (
    UserPromptOnlyHumanScoreComparisonReport,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_report_retains_comparison_reconstructed_from_temporary_sqlite(tmp_path: Path) -> None:
    database = tmp_path / "benchmark-traces.db"
    trace_store = SQLiteUserPromptOnlyTraceSetStore(database)
    trace_store.initialize()
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(trace_store)
    completed_storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        trace_storage,
    )
    for run_id, offset in (("reference-run", 0), ("candidate-run", 1)):
        trace_set = _trace_set(run_id)
        trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
        completed_storage.store(
            StoreUserPromptOnlyCompletedHumanScoringSheetRequest(
                completed_sheet=_completed_sheet(trace_set, offset=offset)
            )
        )

    result = UserPromptOnlyHumanScoreComparisonReportProducer(
        UserPromptOnlyHumanScoreComparator(UserPromptOnlyHumanScoreAggregator(completed_storage))
    ).produce("reference-run", "candidate-run")

    assert isinstance(result, UserPromptOnlyHumanScoreComparisonReport)
    assert result.comparison.reference_run_id == "reference-run"
    assert result.comparison.candidate_run_id == "candidate-run"
    assert result.comparison.cross_rubric_comparison.difference.numerator == 2
    assert result.comparison.reference_aggregation.source_completed_sheet.document_bytes
    assert result.comparison.candidate_aggregation.source_completed_sheet.document_bytes
    assert database.is_file()
