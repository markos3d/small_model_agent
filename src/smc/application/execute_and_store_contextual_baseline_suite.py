"""Execute, trace, and immutably store one complete contextual suite run."""

from __future__ import annotations

from re import fullmatch

from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
    ContextualBaselineSuiteExecutionResult,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    StoreContextualTraceSetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.contextual_baseline_runtime_observation_set import (
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_trace import CONTEXTUAL_BASELINE_RUN_ID_PATTERN
from smc.domain.contextual_baseline_trace_construction import (
    CANONICAL_CONTEXTUAL_BASELINE_TRACE_CONSTRUCTION_V1,
    ContextualBaselineTraceConstructionFailure,
    ContextualBaselineTraceConstructionFailureReason,
    ContextualBaselineTraceConstructionOutcome,
)
from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from smc.domain.contextual_trace_storage import ContextualTraceStoreResult
from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyExecutableRunnerConfiguration,
)

type ContextualBaselineRunResult = (
    ContextualBaselineSuiteExecutionResult
    | ContextualBaselineTraceConstructionFailure
    | ContextualTraceStoreResult
)


class ContextualBaselineRunCoordinator:
    """Own pre-invocation run identity and post-observation immutable persistence."""

    def __init__(
        self,
        suite_execution: ContextualBaselineSuiteExecutionCoordinator,
        trace_builder: DeterministicContextualBaselineTraceSetBuilder,
        trace_storage: ContextualTraceSetStorageCoordinator,
    ) -> None:
        self._suite_execution = suite_execution
        self._trace_builder = trace_builder
        self._trace_storage = trace_storage

    def execute(
        self,
        run_id: str,
        load_result: BenchmarkSuiteJsonLoadSuccess,
        baseline_identity: BenchmarkBaselineIdentity,
        runner_configuration: UserPromptOnlyExecutableRunnerConfiguration,
    ) -> ContextualBaselineRunResult:
        if not isinstance(run_id, str) or (
            fullmatch(CONTEXTUAL_BASELINE_RUN_ID_PATTERN, run_id) is None
        ):
            return ContextualBaselineTraceConstructionFailure(
                format_identity=CANONICAL_CONTEXTUAL_BASELINE_TRACE_CONSTRUCTION_V1,
                outcome=ContextualBaselineTraceConstructionOutcome.FAILED,
                reason=ContextualBaselineTraceConstructionFailureReason.INVALID_RUN_ID,
            )
        execution = self._suite_execution.execute(
            load_result, baseline_identity, runner_configuration
        )
        if not isinstance(execution, ContextualBaselineRuntimeObservationSet):
            return execution
        trace_set = self._trace_builder.build(run_id, execution)
        if not isinstance(trace_set, ContextualBaselineTraceSet):
            return trace_set
        return self._trace_storage.store(StoreContextualTraceSetRequest(trace_set=trace_set))
