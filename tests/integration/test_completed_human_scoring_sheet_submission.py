from pathlib import Path

from smc.adapters.filesystem.completed_human_scoring_sheet_json_loader import (
    ExplicitPathCompletedHumanScoringSheetJsonLoader,
)
from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    GetUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.application.submit_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_explicit_file_submits_through_ingestion_into_temporary_sqlite(tmp_path: Path) -> None:
    database = tmp_path / "benchmark-traces.db"
    trace_set = _trace_set()
    trace_store = SQLiteUserPromptOnlyTraceSetStore(database)
    trace_store.initialize()
    traces = UserPromptOnlyTraceSetStorageCoordinator(trace_store)
    traces.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    source_path = tmp_path / "completed.json"
    source_path.write_bytes(_completed_sheet(trace_set).document_bytes)
    storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        traces,
    )
    submission = UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator(
        UserPromptOnlyHumanScoringSheetIngestor(traces),
        storage,
    )

    stored = submission.submit(ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path))
    found = storage.get(GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id))

    assert isinstance(stored, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert isinstance(found, UserPromptOnlyCompletedHumanScoringSheetFound)
    assert found.completed_sheet.document_bytes == source_path.read_bytes()
    assert found.completed_sheet.source_trace_set == trace_set
