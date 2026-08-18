from __future__ import annotations

from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    GetUserPromptOnlyCompletedHumanScoringSheetRequest,
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceSetStored
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_completed_sheet_persists_and_reconstructs_from_temporary_sqlite(
    tmp_path: Path,
) -> None:
    database = tmp_path / "benchmark-traces.db"
    trace_set = _trace_set()
    trace_store = SQLiteUserPromptOnlyTraceSetStore(database)
    trace_store.initialize()
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(trace_store)
    assert isinstance(
        trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set)),
        UserPromptOnlyTraceSetStored,
    )
    completed = _completed_sheet(trace_set)
    storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        trace_storage,
    )

    stored = storage.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=completed)
    )

    restarted_trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(database)
    )
    restarted_storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        restarted_trace_storage,
    )
    found = restarted_storage.get(
        GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id)
    )

    assert isinstance(stored, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert stored.completed_sheet is completed
    assert isinstance(found, UserPromptOnlyCompletedHumanScoringSheetFound)
    assert found.completed_sheet.document_bytes == completed.document_bytes
    assert found.completed_sheet.task_scores == completed.task_scores
    assert found.completed_sheet.source_trace_set == trace_set
