"""Closed Phase 5 contract for task-keyed user-prompt-only execution attempts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import (
    CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
    BenchmarkSuiteJsonDecodingOutcome,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_suite_json_loading import (
    CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
    BenchmarkSuiteJsonLoadOutcome,
)
from smc.domain.benchmark_task import CANONICAL_BENCHMARK_TASK_V1, BenchmarkTask
from smc.domain.benchmark_task_preparation import (
    CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
    BenchmarkTaskPreparationOutcome,
)
from smc.domain.user_prompt_only_baseline_input_preparation import (
    CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
    UserPromptOnlyBaselineInputPreparationOutcome,
)
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    InvocationMessage,
    InvocationMessageRole,
    UserPromptOnlyRunSpecificationOutcome,
)

type UserPromptOnlyExecutionAttempt = (
    UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure
)


class UserPromptOnlyExecutionAttemptSetFormatIdentity(BaseModel):
    """Stable name and version of the execution-attempt-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1 = (
    UserPromptOnlyExecutionAttemptSetFormatIdentity(
        name="canonical_user_prompt_only_execution_attempt_set",
        version=1,
    )
)


class UserPromptOnlyTaskExecutionAttempt(BaseModel):
    """One suite task ID and its unchanged boundary-crossing invocation result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    invocation_result: (
        InstanceOf[UserPromptOnlyInvocationSuccess] | InstanceOf[UserPromptOnlyInvocationFailure]
    )

    @model_validator(mode="after")
    def validate_task_identity(self) -> UserPromptOnlyTaskExecutionAttempt:
        baseline_preparation = self.invocation_result.source_run_specification.source_preparation
        source_task = baseline_preparation.source_preparation.selected_task
        if self.task_id != source_task.task_id:
            raise ValueError("execution-attempt task ID must match its source task")
        return self


class UserPromptOnlyExecutionAttemptSet(BaseModel):
    """Exactly one canonical boundary-crossing attempt per supplied suite task."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyExecutionAttemptSetFormatIdentity
    source_suite: InstanceOf[BenchmarkSuite]
    task_attempts: tuple[InstanceOf[UserPromptOnlyTaskExecutionAttempt], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_contract(self) -> UserPromptOnlyExecutionAttemptSet:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1:
            raise ValueError("execution attempt set requires the supported format identity")

        if self.source_suite.format_identity != CANONICAL_BENCHMARK_SUITE_V1:
            raise ValueError("execution attempt set requires a canonical benchmark suite")

        attempt_task_ids = tuple(item.task_id for item in self.task_attempts)
        if len(set(attempt_task_ids)) != len(attempt_task_ids):
            raise ValueError("execution attempt set task IDs must be unique")

        suite_tasks = self.source_suite.tasks
        suite_task_ids = tuple(task.task_id for task in suite_tasks)
        if suite_task_ids != tuple(sorted(suite_task_ids)) or any(
            task.format_identity != CANONICAL_BENCHMARK_TASK_V1 for task in suite_tasks
        ):
            raise ValueError("execution attempt set requires canonical suite tasks")
        if set(attempt_task_ids).difference(suite_task_ids):
            raise ValueError("execution attempt set contains unknown task IDs")
        if set(suite_task_ids).difference(attempt_task_ids):
            raise ValueError("execution attempt set is missing suite task IDs")

        attempts_by_task_id = {item.task_id: item for item in self.task_attempts}
        canonical_attempts = tuple(attempts_by_task_id[task_id] for task_id in suite_task_ids)
        object.__setattr__(self, "task_attempts", canonical_attempts)

        for suite_task, attempt in zip(suite_tasks, canonical_attempts, strict=True):
            _validate_source_chain(self.source_suite, suite_task, attempt.invocation_result)
        return self


def validate_canonical_user_prompt_only_execution_attempt(
    task_attempt: UserPromptOnlyTaskExecutionAttempt,
) -> None:
    """Fail closed unless one task binding retains a complete canonical source chain."""

    invocation_result = task_attempt.invocation_result
    task_preparation = (
        invocation_result.source_run_specification.source_preparation.source_preparation
    )
    load_result = task_preparation.source_load_result
    decoding_result = load_result.decoding_result
    if not isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess):
        raise ValueError("execution attempt requires successful decoded suite evidence")

    source_suite = decoding_result.suite
    if source_suite.format_identity != CANONICAL_BENCHMARK_SUITE_V1:
        raise ValueError("execution attempt requires a canonical benchmark suite")
    suite_tasks = source_suite.tasks
    suite_task_ids = tuple(task.task_id for task in suite_tasks)
    if len(set(suite_task_ids)) != len(suite_task_ids):
        raise ValueError("execution attempt requires unique canonical suite task IDs")
    if suite_task_ids != tuple(sorted(suite_task_ids)) or any(
        task.format_identity != CANONICAL_BENCHMARK_TASK_V1 for task in suite_tasks
    ):
        raise ValueError("execution attempt requires canonical suite tasks")

    matching_tasks = tuple(task for task in suite_tasks if task.task_id == task_attempt.task_id)
    if len(matching_tasks) != 1 or task_preparation.selected_task is not matching_tasks[0]:
        raise ValueError("execution attempt must preserve its matching supplied suite task")
    _validate_source_chain(source_suite, matching_tasks[0], invocation_result)


def _validate_source_chain(
    source_suite: BenchmarkSuite,
    suite_task: BenchmarkTask,
    attempt: UserPromptOnlyExecutionAttempt,
) -> None:
    if not isinstance(
        attempt,
        UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure,
    ):
        raise ValueError("execution attempt set requires boundary-crossing invocation results")
    expected_outcome = (
        UserPromptOnlyInvocationOutcome.SUCCEEDED
        if isinstance(attempt, UserPromptOnlyInvocationSuccess)
        else UserPromptOnlyInvocationOutcome.FAILED
    )
    if (
        attempt.format_identity != CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1
        or attempt.outcome is not expected_outcome
    ):
        raise ValueError("execution attempt set requires canonical invocation results")
    if isinstance(attempt, UserPromptOnlyInvocationSuccess) and (
        not isinstance(attempt.output_text, str) or not attempt.output_text
    ):
        raise ValueError("execution attempt set requires canonical invocation results")
    if isinstance(attempt, UserPromptOnlyInvocationFailure) and not isinstance(
        attempt.reason, UserPromptOnlyInvocationFailureReason
    ):
        raise ValueError("execution attempt set requires canonical invocation results")

    run_specification = attempt.source_run_specification
    expected_messages = (
        InvocationMessage(
            role=InvocationMessageRole.USER,
            content=run_specification.source_preparation.baseline_input,
        ),
    )
    if (
        run_specification.format_identity != CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1
        or run_specification.outcome is not UserPromptOnlyRunSpecificationOutcome.SUCCEEDED
        or run_specification.runner_configuration
        != QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
        or run_specification.system_prompt is not None
        or run_specification.messages != expected_messages
    ):
        raise ValueError("execution attempt set requires canonical Qwen3.8 run specifications")

    baseline_preparation = run_specification.source_preparation
    task_preparation = baseline_preparation.source_preparation
    if (
        baseline_preparation.format_identity
        != CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1
        or baseline_preparation.outcome
        is not UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED
        or baseline_preparation.baseline_input != task_preparation.selected_task.prompt
    ):
        raise ValueError("execution attempt set requires canonical baseline preparations")
    if (
        task_preparation.format_identity != CANONICAL_BENCHMARK_TASK_PREPARATION_V1
        or task_preparation.outcome is not BenchmarkTaskPreparationOutcome.SUCCEEDED
    ):
        raise ValueError("execution attempt set requires canonical task preparations")
    if task_preparation.baseline_identity is not BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
        raise ValueError("execution attempt set requires the user_prompt_only baseline")
    if task_preparation.selected_task is not suite_task:
        raise ValueError("execution attempt set must preserve the matching supplied suite task")

    load_result = task_preparation.source_load_result
    decoding_result = load_result.decoding_result
    if (
        load_result.loader_identity != CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1
        or load_result.outcome is not BenchmarkSuiteJsonLoadOutcome.SUCCEEDED
    ):
        raise ValueError("execution attempt set requires canonical loader evidence")
    if not isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess):
        raise ValueError("execution attempt set requires successful decoded suite evidence")
    if (
        decoding_result.decoder_identity != CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1
        or decoding_result.outcome is not BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED
        or load_result.document_bytes != decoding_result.document_bytes
    ):
        raise ValueError("execution attempt set requires canonical decoder evidence")
    if decoding_result.suite is not source_suite:
        raise ValueError("execution attempt set source chains must preserve the supplied suite")
