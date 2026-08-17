import json
from pathlib import Path

from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_trace_construction import UserPromptOnlyTraceConstructionFailure
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetStored,
)
from tests.unit.test_build_and_store_user_prompt_only_trace_set import (
    _RecordingTraceSetStorageFake,
)
from tests.unit.test_user_prompt_only_trace_set import _observation_set

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
BUILD_AND_STORE_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-build-and-store-v1.json"


def test_versioned_user_prompt_only_trace_build_and_store_contract() -> None:
    expected = json.loads(BUILD_AND_STORE_EXPECTED.read_text(encoding="utf-8"))
    observation_set = _observation_set()
    storage = _RecordingTraceSetStorageFake()
    storage_coordinator = UserPromptOnlyTraceSetStorageCoordinator(storage)
    coordinator = UserPromptOnlyTraceSetBuildAndStoreCoordinator(
        DeterministicUserPromptOnlyTraceSetBuilder(),
        storage_coordinator,
    )

    stored = coordinator.build_and_store("suite-run-001", observation_set)
    failure = coordinator.build_and_store(" invalid", observation_set)
    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)
    found = storage_coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="suite-run-001"))
    assert isinstance(found, UserPromptOnlyTraceSetFound)

    projection = {
        "storage_format_identity": stored.format_identity.model_dump(mode="json"),
        "store_outcome": stored.outcome.value,
        "lookup_outcome": found.outcome.value,
        "run_id": stored.source_trace_set.run_id,
        "task_ids": [trace.task_id for trace in stored.source_trace_set.traces],
        "stored_identity_preserved": (
            stored.source_trace_set.source_observation_set is observation_set
        ),
        "found_identity_preserved": found.source_trace_set is stored.source_trace_set,
        "failure_format_identity": failure.format_identity.model_dump(mode="json"),
        "failure_outcome": failure.outcome.value,
        "failure_reason": failure.reason.value,
        "failure_reached_storage": storage.create_calls != 1,
    }

    assert projection == expected
