from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.produce_user_prompt_only_human_scoring_report import (
    UserPromptOnlyHumanScoringReportProducer,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_scoring_report import UserPromptOnlyHumanScoringReport
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_report_reads_persisted_sheet_through_temporary_sqlite_database(
    tmp_path: Path,
) -> None:
    database = tmp_path / "benchmark-traces.db"
    trace_store = SQLiteUserPromptOnlyTraceSetStore(database)
    trace_store.initialize()
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(trace_store)
    trace_set = _trace_set()
    trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    completed_storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        trace_storage,
    )
    completed = _completed_sheet(trace_set)
    completed_storage.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=completed)
    )

    result = UserPromptOnlyHumanScoringReportProducer(completed_storage).produce(trace_set.run_id)

    assert isinstance(result, UserPromptOnlyHumanScoringReport)
    assert result.source_completed_sheet.document_bytes == completed.document_bytes
    assert tuple(item.scores for item in result.task_scores) == tuple(
        item.scores for item in completed.task_scores
    )
    assert database.is_file()
