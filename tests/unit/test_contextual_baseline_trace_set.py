from pathlib import Path

from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_runtime_observation_set import (
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_trace_construction import (
    ContextualBaselineTraceConstructionFailure,
    ContextualBaselineTraceConstructionFailureReason,
)
from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_execute_contextual_baseline_suite import (
    _AgentsInputPreparer,
    _load,
    _runner,
)


def _observations(tmp_path: Path) -> ContextualBaselineRuntimeObservationSet:
    result = ContextualBaselineSuiteExecutionCoordinator(_AgentsInputPreparer(), _runner()).execute(
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, ContextualBaselineRuntimeObservationSet)
    return result


def test_builds_one_identity_preserving_trace_per_observation(tmp_path: Path) -> None:
    observations = _observations(tmp_path)

    result = DeterministicContextualBaselineTraceSetBuilder().build("agents-run-1", observations)

    assert isinstance(result, ContextualBaselineTraceSet)
    assert result.run_id == "agents-run-1"
    assert result.baseline_identity is BenchmarkBaselineIdentity.AGENTS_MD
    assert len(result.traces) == len(observations.observations)
    for trace, observation in zip(result.traces, observations.observations, strict=True):
        assert trace.source_observation is observation
        assert trace.source_attempt is observation.source_attempt
        assert trace.trace_key == ("agents-run-1", observation.source_attempt.task_id)


def test_invalid_run_id_fails_closed(tmp_path: Path) -> None:
    result = DeterministicContextualBaselineTraceSetBuilder().build(
        " invalid", _observations(tmp_path)
    )

    assert isinstance(result, ContextualBaselineTraceConstructionFailure)
    assert result.reason is ContextualBaselineTraceConstructionFailureReason.INVALID_RUN_ID


def test_trace_set_canonicalizes_caller_trace_order(tmp_path: Path) -> None:
    result = DeterministicContextualBaselineTraceSetBuilder().build(
        "agents-run-2", _observations(tmp_path)
    )
    assert isinstance(result, ContextualBaselineTraceSet)

    reordered = ContextualBaselineTraceSet(
        format_identity=result.format_identity,
        run_id=result.run_id,
        source_observation_set=result.source_observation_set,
        traces=tuple(reversed(result.traces)),
    )

    assert reordered.traces == result.traces
