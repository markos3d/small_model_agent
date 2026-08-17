"""Closed Phase 5 contract for task-keyed successful user-prompt-only invocations."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import (
    CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
    BenchmarkSuiteJsonDecodingOutcome,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_suite_json_loading import (
    CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
    BenchmarkSuiteJsonLoadOutcome,
)
from smc.domain.benchmark_task import BenchmarkTask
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


class UserPromptOnlyInvocationResultSetFormatIdentity(BaseModel):
    """Stable name and version of the invocation-result-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1 = (
    UserPromptOnlyInvocationResultSetFormatIdentity(
        name="canonical_user_prompt_only_invocation_result_set",
        version=1,
    )
)


class UserPromptOnlyTaskInvocationResult(BaseModel):
    """One explicit suite task ID and its unchanged successful invocation result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    invocation_result: InstanceOf[UserPromptOnlyInvocationSuccess]

    @model_validator(mode="after")
    def validate_task_identity(self) -> UserPromptOnlyTaskInvocationResult:
        run_specification = self.invocation_result.source_run_specification
        baseline_preparation = run_specification.source_preparation
        source_task = baseline_preparation.source_preparation.selected_task
        if self.task_id != source_task.task_id:
            raise ValueError("invocation-result binding task ID must match its source task")
        return self


class UserPromptOnlyInvocationResultSet(BaseModel):
    """Exactly one successful canonical invocation for every task in one supplied suite."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyInvocationResultSetFormatIdentity
    source_suite: InstanceOf[BenchmarkSuite]
    task_results: tuple[InstanceOf[UserPromptOnlyTaskInvocationResult], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_contract(self) -> UserPromptOnlyInvocationResultSet:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1:
            raise ValueError("invocation result set requires the supported format identity")

        result_task_ids = tuple(item.task_id for item in self.task_results)
        if len(set(result_task_ids)) != len(result_task_ids):
            raise ValueError("invocation result set task IDs must be unique")

        suite_tasks = self.source_suite.tasks
        suite_task_ids = tuple(task.task_id for task in suite_tasks)
        unknown_task_ids = set(result_task_ids).difference(suite_task_ids)
        if unknown_task_ids:
            raise ValueError("invocation result set contains unknown task IDs")
        missing_task_ids = set(suite_task_ids).difference(result_task_ids)
        if missing_task_ids:
            raise ValueError("invocation result set is missing suite task IDs")

        results_by_task_id = {item.task_id: item for item in self.task_results}
        canonical_results = tuple(results_by_task_id[task_id] for task_id in suite_task_ids)
        object.__setattr__(self, "task_results", canonical_results)

        for suite_task, binding in zip(suite_tasks, canonical_results, strict=True):
            _validate_source_chain(self.source_suite, suite_task, binding.invocation_result)
        return self


def _validate_source_chain(
    source_suite: BenchmarkSuite,
    suite_task: BenchmarkTask,
    result: UserPromptOnlyInvocationSuccess,
) -> None:
    if (
        result.format_identity != CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1
        or result.outcome is not UserPromptOnlyInvocationOutcome.SUCCEEDED
        or not isinstance(result.output_text, str)
        or not result.output_text
    ):
        raise ValueError("invocation result set requires canonical successful results")
    run_specification = result.source_run_specification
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
        raise ValueError("invocation result set requires canonical Qwen3.8 run specifications")

    baseline_preparation = run_specification.source_preparation
    task_preparation = baseline_preparation.source_preparation
    if (
        baseline_preparation.format_identity
        != CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1
        or baseline_preparation.outcome
        is not UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED
        or baseline_preparation.baseline_input != task_preparation.selected_task.prompt
    ):
        raise ValueError("invocation result set requires canonical baseline preparations")
    if (
        task_preparation.format_identity != CANONICAL_BENCHMARK_TASK_PREPARATION_V1
        or task_preparation.outcome is not BenchmarkTaskPreparationOutcome.SUCCEEDED
    ):
        raise ValueError("invocation result set requires canonical task preparations")
    if task_preparation.baseline_identity is not BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
        raise ValueError("invocation result set requires the user_prompt_only baseline")
    if task_preparation.selected_task is not suite_task:
        raise ValueError("invocation result set must preserve the matching supplied suite task")

    load_result = task_preparation.source_load_result
    decoding_result = load_result.decoding_result
    if (
        load_result.loader_identity != CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1
        or load_result.outcome is not BenchmarkSuiteJsonLoadOutcome.SUCCEEDED
    ):
        raise ValueError("invocation result set requires canonical loader evidence")
    if not isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess):
        raise ValueError("invocation result set requires successful decoded suite evidence")
    if (
        decoding_result.decoder_identity != CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1
        or decoding_result.outcome is not BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED
        or load_result.document_bytes != decoding_result.document_bytes
    ):
        raise ValueError("invocation result set requires canonical decoder evidence")
    if decoding_result.suite is not source_suite:
        raise ValueError("invocation result set source chains must preserve the supplied suite")
