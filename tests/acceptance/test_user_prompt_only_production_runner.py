"""Acceptance: the production runner adapter feeds the complete trace chain."""

from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    HttpTransportResponse,
    OpenAiCompatibleRunnerEndpointConfiguration,
    OpenAiCompatibleUserPromptOnlyRunner,
)
from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.execute_user_prompt_only_run import UserPromptOnlyRunExecutor
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttemptSet,
    UserPromptOnlyTaskExecutionAttempt,
)
from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    UserPromptOnlyRuntimeObservation,
)
from smc.domain.user_prompt_only_runtime_observation_set import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
    UserPromptOnlyRuntimeObservationSet,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetStored,
)
from tests.unit.test_prepare_user_prompt_only_run_specification import _load

SERVED_MODEL_ID = "unsloth/Qwen3.8-27B-NVFP4"


class OneSuccessThenTimeoutTransport:
    """Admit the first exchange, then fail the second like an unreachable host."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, url: str, body: bytes, timeout_ms: int) -> HttpTransportResponse:
        self.calls += 1
        if self.calls > 1:
            raise TimeoutError("endpoint unreachable")
        document = {
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "model": SERVED_MODEL_ID,
            "system_fingerprint": "vllm-0.11.0-1a2b3c4",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "A grounded answer.\n"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 42, "completion_tokens": 7, "total_tokens": 49},
        }
        return HttpTransportResponse(status_code=200, body=json.dumps(document).encode("utf-8"))


def test_production_runner_evidence_flows_into_the_stored_trace_set(tmp_path: Path) -> None:
    load_result = _load()
    decoding_result = load_result.decoding_result
    assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
    suite = decoding_result.suite

    runner = OpenAiCompatibleUserPromptOnlyRunner(
        OpenAiCompatibleRunnerEndpointConfiguration(
            base_url="http://localhost:8000",
            served_model_id=SERVED_MODEL_ID,
            request_timeout_ms=60_000,
        ),
        OneSuccessThenTimeoutTransport(),
    )
    executor = UserPromptOnlyRunExecutor(runner)

    attempts: list[UserPromptOnlyTaskExecutionAttempt] = []
    observations: list[UserPromptOnlyRuntimeObservation] = []
    for task in suite.tasks:
        task_preparation = DeterministicBenchmarkTaskPreparer().prepare(
            load_result,
            task.task_id,
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        )
        assert isinstance(task_preparation, BenchmarkTaskPreparationSuccess)
        baseline_preparation = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(
            task_preparation
        )
        assert isinstance(baseline_preparation, UserPromptOnlyBaselineInputPreparationSuccess)
        run_specification = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
            baseline_preparation,
            QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
        )
        assert isinstance(run_specification, UserPromptOnlyRunSpecificationSuccess)

        result = executor.execute(run_specification)
        assert isinstance(
            result,
            UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure,
        )
        evidence = runner.take_invocation_evidence()
        attempt = UserPromptOnlyTaskExecutionAttempt(
            task_id=task.task_id,
            invocation_result=result,
        )
        attempts.append(attempt)
        observations.append(
            UserPromptOnlyRuntimeObservation(
                format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
                source_attempt=attempt,
                runtime_evidence=evidence.runtime_evidence,
                elapsed_time_evidence=evidence.elapsed_time_evidence,
                token_count_evidence=evidence.token_count_evidence,
                termination_evidence=evidence.termination_evidence,
            )
        )

    first_result = attempts[0].invocation_result
    second_result = attempts[1].invocation_result
    assert isinstance(first_result, UserPromptOnlyInvocationSuccess)
    assert first_result.output_text == "A grounded answer.\n"
    assert isinstance(second_result, UserPromptOnlyInvocationFailure)
    assert second_result.reason is UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION

    observation_set = UserPromptOnlyRuntimeObservationSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
        source_attempt_set=UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=tuple(attempts),
        ),
        observations=tuple(observations),
    )

    store = SQLiteUserPromptOnlyTraceSetStore(tmp_path / "benchmark-traces.db")
    store.initialize()
    storage_coordinator = UserPromptOnlyTraceSetStorageCoordinator(store)
    coordinator = UserPromptOnlyTraceSetBuildAndStoreCoordinator(
        DeterministicUserPromptOnlyTraceSetBuilder(),
        storage_coordinator,
    )

    stored = coordinator.build_and_store("suite-run-001", observation_set)
    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    assert stored.source_trace_set.source_observation_set is observation_set

    found = storage_coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="suite-run-001"))
    assert isinstance(found, UserPromptOnlyTraceSetFound)
    assert found.source_trace_set.run_id == "suite-run-001"
    assert tuple(trace.task_id for trace in found.source_trace_set.traces) == tuple(
        task.task_id for task in suite.tasks
    )
