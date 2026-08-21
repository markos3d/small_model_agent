from pathlib import Path

from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.application.execute_and_store_contextual_baseline_suite import (
    ContextualBaselineRunCoordinator,
)
from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
)
from smc.application.store_contextual_trace_set import ContextualTraceSetStorageCoordinator
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_construction import (
    ContextualBaselineTraceConstructionFailure,
    ContextualBaselineTraceConstructionFailureReason,
)
from smc.domain.contextual_trace_storage import ContextualTraceSetStored
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_execute_contextual_baseline_suite import (
    _AgentsInputPreparer,
    _load,
    _runner,
)
from tests.unit.test_openai_compatible_user_prompt_only_runner import (
    RecordingTransport,
    _completion_document,
    _response,
)
from tests.unit.test_store_contextual_trace_set import _Storage


def _coordinator(
    transport: RecordingTransport,
    storage: _Storage,
) -> ContextualBaselineRunCoordinator:
    return ContextualBaselineRunCoordinator(
        ContextualBaselineSuiteExecutionCoordinator(_AgentsInputPreparer(), _runner(transport)),
        DeterministicContextualBaselineTraceSetBuilder(),
        ContextualTraceSetStorageCoordinator(storage),
    )


def test_executes_builds_and_stores_one_complete_contextual_run(tmp_path: Path) -> None:
    transport = RecordingTransport(_response(_completion_document()))
    storage = _Storage()

    result = _coordinator(transport, storage).execute(
        "contextual-run-1",
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualTraceSetStored)
    assert result.source_trace_set.run_id == "contextual-run-1"
    assert len(transport.calls) == len(result.source_trace_set.traces)
    assert (BenchmarkBaselineIdentity.AGENTS_MD, "contextual-run-1") in storage.documents


def test_invalid_run_id_stops_before_any_invocation(tmp_path: Path) -> None:
    transport = RecordingTransport(_response(_completion_document()))

    result = _coordinator(transport, _Storage()).execute(
        " invalid",
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualBaselineTraceConstructionFailure)
    assert result.reason is ContextualBaselineTraceConstructionFailureReason.INVALID_RUN_ID
    assert transport.calls == []
