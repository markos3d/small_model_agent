"""Acceptance: one suite run flows through the orchestration into stored traces."""

from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    OpenAiCompatibleRunnerEndpointConfiguration,
    OpenAiCompatibleUserPromptOnlyRunner,
)
from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.execute_user_prompt_only_suite import (
    UserPromptOnlySuiteExecutionCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from smc.domain.user_prompt_only_trace_construction import (
    UserPromptOnlyTraceConstructionFailure,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetStored,
)
from tests.acceptance.test_user_prompt_only_production_runner import (
    SERVED_MODEL_ID,
    OneSuccessThenTimeoutTransport,
)
from tests.unit.test_prepare_user_prompt_only_run_specification import _load

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
SUITE_EXECUTION_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-suite-execution-v1.json"


def test_versioned_user_prompt_only_suite_execution_contract(tmp_path: Path) -> None:
    expected = json.loads(SUITE_EXECUTION_EXPECTED.read_text(encoding="utf-8"))
    load_result = _load()
    transport = OneSuccessThenTimeoutTransport()
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        OpenAiCompatibleRunnerEndpointConfiguration(
            base_url="http://localhost:8000",
            served_model_id=SERVED_MODEL_ID,
            request_timeout_ms=60_000,
        ),
        transport,
    )
    store = SQLiteUserPromptOnlyTraceSetStore(tmp_path / "benchmark-traces.db")
    store.initialize()
    storage_coordinator = UserPromptOnlyTraceSetStorageCoordinator(store)
    coordinator = UserPromptOnlySuiteExecutionCoordinator(
        runner,
        UserPromptOnlyTraceSetBuildAndStoreCoordinator(
            DeterministicUserPromptOnlyTraceSetBuilder(),
            storage_coordinator,
        ),
    )

    stored = coordinator.execute(
        "suite-run-001",
        load_result,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    transport_calls_after_run = transport.calls
    invalid = coordinator.execute(
        " invalid",
        load_result,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(invalid, UserPromptOnlyTraceConstructionFailure)
    found = storage_coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="suite-run-001"))
    assert isinstance(found, UserPromptOnlyTraceSetFound)

    trace_set = found.source_trace_set
    projection = {
        "storage_format_identity": stored.format_identity.model_dump(mode="json"),
        "store_outcome": stored.outcome.value,
        "lookup_outcome": found.outcome.value,
        "run_id": trace_set.run_id,
        "task_ids": [trace.task_id for trace in trace_set.traces],
        "attempt_outcomes": [
            trace.source_attempt.invocation_result.outcome.value for trace in trace_set.traces
        ],
        "transport_calls": transport_calls_after_run,
        "lookup_equals_stored": found.source_trace_set == stored.source_trace_set,
        "invalid_run_id_reason": invalid.reason.value,
        "invalid_run_id_invoked_runner": transport.calls != transport_calls_after_run,
    }

    assert projection == expected
