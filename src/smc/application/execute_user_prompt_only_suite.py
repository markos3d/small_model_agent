"""Execute one complete benchmark suite under the user-prompt-only baseline."""

from __future__ import annotations

from re import fullmatch

from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.execute_user_prompt_only_run import UserPromptOnlyRunExecutor
from smc.application.ports.user_prompt_only_runner import (
    UserPromptOnlyEvidenceTakingRunnerPort,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationFailure
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationFailure,
)
from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttemptSet,
    UserPromptOnlyTaskExecutionAttempt,
)
from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyExecutableRunnerConfiguration,
    UserPromptOnlyRunSpecificationFailure,
)
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    UserPromptOnlyRuntimeObservation,
)
from smc.domain.user_prompt_only_runtime_observation_set import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
    UserPromptOnlyRuntimeObservationSet,
)
from smc.domain.user_prompt_only_suite_execution import (
    CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1,
    UserPromptOnlySuiteExecutionFailure,
    UserPromptOnlySuiteExecutionFailureReason,
    UserPromptOnlySuiteExecutionOutcome,
)
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN
from smc.domain.user_prompt_only_trace_construction import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
    UserPromptOnlyTraceConstructionFailure,
    UserPromptOnlyTraceConstructionFailureReason,
    UserPromptOnlyTraceConstructionOutcome,
)
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceStoreResult

type UserPromptOnlySuiteExecutionResult = (
    BenchmarkSuiteJsonDecodingFailure
    | BenchmarkTaskPreparationFailure
    | UserPromptOnlyBaselineInputPreparationFailure
    | UserPromptOnlyRunSpecificationFailure
    | UserPromptOnlySuiteExecutionFailure
    | UserPromptOnlyTraceConstructionFailure
    | UserPromptOnlyTraceStoreResult
)


class UserPromptOnlySuiteExecutionCoordinator:
    """Drive every suite task through the closed chain, then store or fail closed."""

    def __init__(
        self,
        runner: UserPromptOnlyEvidenceTakingRunnerPort,
        build_and_store_coordinator: UserPromptOnlyTraceSetBuildAndStoreCoordinator,
    ) -> None:
        self._runner = runner
        self._executor = UserPromptOnlyRunExecutor(runner)
        self._task_preparer = DeterministicBenchmarkTaskPreparer()
        self._baseline_input_preparer = DeterministicUserPromptOnlyBaselineInputPreparer()
        self._run_specification_preparer = DeterministicUserPromptOnlyRunSpecificationPreparer()
        self._build_and_store_coordinator = build_and_store_coordinator

    def execute(
        self,
        run_id: str,
        load_result: BenchmarkSuiteJsonLoadSuccess,
        runner_configuration: UserPromptOnlyExecutableRunnerConfiguration,
    ) -> UserPromptOnlySuiteExecutionResult:
        if not isinstance(run_id, str) or (
            fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, run_id) is None
        ):
            return UserPromptOnlyTraceConstructionFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
                outcome=UserPromptOnlyTraceConstructionOutcome.FAILED,
                reason=UserPromptOnlyTraceConstructionFailureReason.INVALID_RUN_ID,
            )
        decoding_result = load_result.decoding_result
        if isinstance(decoding_result, BenchmarkSuiteJsonDecodingFailure):
            return decoding_result

        attempts: list[UserPromptOnlyTaskExecutionAttempt] = []
        observations: list[UserPromptOnlyRuntimeObservation] = []
        for task in decoding_result.suite.tasks:
            task_preparation = self._task_preparer.prepare(
                load_result,
                task.task_id,
                BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            )
            baseline_preparation = self._baseline_input_preparer.prepare(task_preparation)
            run_specification = self._run_specification_preparer.prepare(
                baseline_preparation,
                runner_configuration,
            )
            result = self._executor.execute(run_specification)
            if not isinstance(
                result,
                UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure,
            ):
                return result
            try:
                evidence = self._runner.take_invocation_evidence()
            except Exception:
                return _failure(
                    task.task_id,
                    UserPromptOnlySuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE,
                )
            attempt = UserPromptOnlyTaskExecutionAttempt(
                task_id=task.task_id,
                invocation_result=result,
            )
            try:
                observation = UserPromptOnlyRuntimeObservation(
                    format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
                    source_attempt=attempt,
                    runtime_evidence=evidence.runtime_evidence,
                    elapsed_time_evidence=evidence.elapsed_time_evidence,
                    token_count_evidence=evidence.token_count_evidence,
                    termination_evidence=evidence.termination_evidence,
                )
            except Exception:
                return _failure(
                    task.task_id,
                    UserPromptOnlySuiteExecutionFailureReason.INCOMPATIBLE_INVOCATION_EVIDENCE,
                )
            attempts.append(attempt)
            observations.append(observation)

        observation_set = UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=UserPromptOnlyExecutionAttemptSet(
                format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
                source_suite=decoding_result.suite,
                task_attempts=tuple(attempts),
            ),
            observations=tuple(observations),
        )
        return self._build_and_store_coordinator.build_and_store(run_id, observation_set)


def _failure(
    task_id: str,
    reason: UserPromptOnlySuiteExecutionFailureReason,
) -> UserPromptOnlySuiteExecutionFailure:
    return UserPromptOnlySuiteExecutionFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1,
        outcome=UserPromptOnlySuiteExecutionOutcome.FAILED,
        reason=reason,
        task_id=task_id,
    )
