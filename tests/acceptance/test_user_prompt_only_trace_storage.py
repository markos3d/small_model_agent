import json
from pathlib import Path

from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetStored,
)
from tests.unit.test_store_user_prompt_only_trace_set import _TraceSetStorageFake
from tests.unit.test_user_prompt_only_trace_set import _trace_set

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
STORAGE_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-storage-v1.json"


def test_persistence_neutral_user_prompt_only_trace_storage_seam() -> None:
    expected = json.loads(STORAGE_EXPECTED.read_text(encoding="utf-8"))
    trace_set = _trace_set()
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(_TraceSetStorageFake())

    stored = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    found = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id=trace_set.run_id))
    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    assert isinstance(found, UserPromptOnlyTraceSetFound)

    projection = {
        "format_identity": stored.format_identity.model_dump(mode="json"),
        "store_outcome": stored.outcome.value,
        "lookup_outcome": found.outcome.value,
        "run_id": found.source_trace_set.run_id,
        "task_ids": [trace.task_id for trace in found.source_trace_set.traces],
        "stored_identity_preserved": stored.source_trace_set is trace_set,
        "found_identity_preserved": found.source_trace_set is trace_set,
    }

    assert projection == expected
