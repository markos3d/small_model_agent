"""Sequentially execute every suite task under one contextual baseline."""

from __future__ import annotations

from pydantic import ValidationError

from smc.application.execute_contextual_baseline_run import (
    ContextualBaselineInvocationResult,
    ContextualBaselineRunExecutor,
)
from smc.application.ports.contextual_baseline_input_preparation import (
    ContextualBaselineInputPreparationPort,
)
from smc.application.ports.contextual_baseline_runner import (
    ContextualBaselineEvidenceTakingRunnerPort,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_contextual_baseline_run_specification import (
    ContextualBaselineInputPreparationResult,
    ContextualBaselineRunSpecificationResult,
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import (
    BenchmarkSuiteJsonDecodingFailure,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.contextual_baseline_execution_attempt_set import (
    CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
    ContextualBaselineExecutionAttemptSet,
    ContextualBaselineTaskExecutionAttempt,
)
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationFailure,
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.contextual_baseline_runtime_observation import (
    CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1,
    ContextualBaselineRuntimeObservation,
)
from smc.domain.contextual_baseline_runtime_observation_set import (
    CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_suite_execution import (
    CANONICAL_CONTEXTUAL_BASELINE_SUITE_EXECUTION_V1,
    ContextualBaselineSuiteExecutionFailure,
    ContextualBaselineSuiteExecutionFailureReason,
    ContextualBaselineSuiteExecutionOutcome,
)
from smc.domain.manual_file_selection import ManualFilesBaselineInputPreparationSuccess
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyExecutableRunnerConfiguration,
)

type ContextualBaselineSuiteExecutionResult = (
    ContextualBaselineRuntimeObservationSet
    | ContextualBaselineSuiteExecutionFailure
    | ContextualBaselineInvocationResult
    | ContextualBaselineRunSpecificationResult
    | ContextualBaselineInputPreparationResult
    | BenchmarkSuiteJsonDecodingFailure
)

_CONTEXTUAL_BASELINES = {
    BenchmarkBaselineIdentity.AGENTS_MD,
    BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
    BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
}


class ContextualBaselineSuiteExecutionCoordinator:
    def __init__(
        self,
        input_preparer: ContextualBaselineInputPreparationPort,
        runner: ContextualBaselineEvidenceTakingRunnerPort,
    ) -> None:
        self._input_preparer = input_preparer
        self._runner = runner
        self._executor = ContextualBaselineRunExecutor(runner)
        self._specification_preparer = DeterministicContextualBaselineRunSpecificationPreparer()

    def execute(
        self,
        load_result: BenchmarkSuiteJsonLoadSuccess,
        baseline_identity: BenchmarkBaselineIdentity,
        runner_configuration: UserPromptOnlyExecutableRunnerConfiguration,
    ) -> ContextualBaselineSuiteExecutionResult:
        if baseline_identity not in _CONTEXTUAL_BASELINES:
            raise ValueError("contextual suite execution requires baseline B, C, or D")
        decoding = load_result.decoding_result
        if isinstance(decoding, BenchmarkSuiteJsonDecodingFailure):
            return decoding
        assert isinstance(decoding, BenchmarkSuiteJsonDecodingSuccess)
        attempts: list[ContextualBaselineTaskExecutionAttempt] = []
        observations: list[ContextualBaselineRuntimeObservation] = []
        task_preparer = DeterministicBenchmarkTaskPreparer()
        for task in decoding.suite.tasks:
            task_preparation = task_preparer.prepare(load_result, task.task_id, baseline_identity)
            assert isinstance(task_preparation, BenchmarkTaskPreparationSuccess)
            baseline_input = self._input_preparer.prepare(task_preparation)
            if not isinstance(
                baseline_input,
                AgentsMdBaselineInputPreparationSuccess
                | ManualFilesBaselineInputPreparationSuccess
                | SmcContextBaselineInputPreparationSuccess,
            ):
                return baseline_input
            if baseline_input.source_preparation is not task_preparation:
                raise ValueError("contextual input preparer disconnected the suite task")
            specification = self._specification_preparer.prepare(
                baseline_input, runner_configuration
            )
            if not isinstance(specification, ContextualBaselineRunSpecificationSuccess):
                return specification
            invocation = self._executor.execute(specification)
            if not isinstance(
                invocation,
                ContextualBaselineInvocationSuccess | ContextualBaselineInvocationFailure,
            ):
                return invocation
            attempt = ContextualBaselineTaskExecutionAttempt(
                task_id=task.task_id,
                invocation_result=invocation,
            )
            try:
                evidence = self._runner.take_invocation_evidence()
            except Exception:
                return _failure(
                    task.task_id,
                    ContextualBaselineSuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE,
                )
            try:
                observation = ContextualBaselineRuntimeObservation(
                    format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1,
                    source_attempt=attempt,
                    runtime_evidence=evidence.runtime_evidence,
                    elapsed_time_evidence=evidence.elapsed_time_evidence,
                    token_count_evidence=evidence.token_count_evidence,
                    termination_evidence=evidence.termination_evidence,
                )
            except (TypeError, ValueError, ValidationError):
                return _failure(
                    task.task_id,
                    ContextualBaselineSuiteExecutionFailureReason.INCOMPATIBLE_INVOCATION_EVIDENCE,
                )
            attempts.append(attempt)
            observations.append(observation)
        attempt_set = ContextualBaselineExecutionAttemptSet(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
            source_suite=decoding.suite,
            task_attempts=tuple(attempts),
        )
        return ContextualBaselineRuntimeObservationSet(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=tuple(observations),
        )


def _failure(
    task_id: str,
    reason: ContextualBaselineSuiteExecutionFailureReason,
) -> ContextualBaselineSuiteExecutionFailure:
    return ContextualBaselineSuiteExecutionFailure(
        format_identity=CANONICAL_CONTEXTUAL_BASELINE_SUITE_EXECUTION_V1,
        outcome=ContextualBaselineSuiteExecutionOutcome.FAILED,
        reason=reason,
        task_id=task_id,
    )
