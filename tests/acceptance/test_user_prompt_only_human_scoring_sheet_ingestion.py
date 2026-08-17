from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
)
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceSetStored
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_completed_sheet_ingests_against_immutable_sqlite_trace_evidence(
    tmp_path: Path,
) -> None:
    trace_set = _trace_set()
    store = SQLiteUserPromptOnlyTraceSetStore(tmp_path / "benchmark-traces.db")
    store.initialize()
    storage = UserPromptOnlyTraceSetStorageCoordinator(store)
    stored = storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    assert isinstance(stored, UserPromptOnlyTraceSetStored)

    sheet = json.loads(canonical_user_prompt_only_human_scoring_sheet_json_text(trace_set))
    for item in sheet["task_scoring_items"]:
        for score_name in item["scores"]:
            item["scores"][score_name] = 4
    document_bytes = (json.dumps(sheet, ensure_ascii=True, indent=2) + "\n").encode("utf-8")

    result = UserPromptOnlyHumanScoringSheetIngestor(storage).ingest(document_bytes)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheet)
    assert result.document_bytes == document_bytes
    assert result.source_trace_set == trace_set
    assert [item.scores.model_dump() for item in result.task_scores] == [
        {
            "task_understanding": 4,
            "selected_files": 4,
            "selected_patterns": 4,
            "rule_compliance": 4,
            "plan_feasibility": 4,
            "risk_awareness": 4,
        },
        {
            "task_understanding": 4,
            "selected_files": 4,
            "selected_patterns": 4,
            "rule_compliance": 4,
            "plan_feasibility": 4,
            "risk_awareness": 4,
        },
    ]
