"""Task-keyed execution attempts for the three contextual baselines."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.agents_md_baseline_input_preparation import (
    CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1,
    AgentsMdBaselineInputPreparationOutcome,
    AgentsMdBaselineInputPreparationSuccess,
)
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
from smc.domain.contextual_baseline_invocation_result import (
    CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1,
    ContextualBaselineInvocationFailure,
    ContextualBaselineInvocationOutcome,
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_run_specification import (
    CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1,
    ContextualBaselineRunSpecificationOutcome,
    ContextualInvocationMessage,
    ContextualInvocationMessageRole,
)
from smc.domain.manual_file_selection import (
    CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1,
    ManualFilesBaselineInputPreparationOutcome,
    ManualFilesBaselineInputPreparationSuccess,
    canonical_manual_files_context_json_text,
)
from smc.domain.smc_context_baseline_input_preparation import (
    CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1,
    SmcContextBaselineInputPreparationOutcome,
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)

type ContextualBaselineExecutionAttempt = (
    ContextualBaselineInvocationSuccess | ContextualBaselineInvocationFailure
)
type ContextualBaselinePreparation = (
    AgentsMdBaselineInputPreparationSuccess
    | ManualFilesBaselineInputPreparationSuccess
    | SmcContextBaselineInputPreparationSuccess
)


class ContextualBaselineExecutionAttemptSetFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1 = (
    ContextualBaselineExecutionAttemptSetFormatIdentity(
        name="canonical_contextual_baseline_execution_attempt_set", version=1
    )
)


class ContextualBaselineTaskExecutionAttempt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    invocation_result: (
        InstanceOf[ContextualBaselineInvocationSuccess]
        | InstanceOf[ContextualBaselineInvocationFailure]
    )

    @model_validator(mode="after")
    def validate_task(self) -> ContextualBaselineTaskExecutionAttempt:
        specification = self.invocation_result.source_run_specification
        preparation = specification.source_preparation
        source_task = preparation.source_preparation.selected_task
        if self.task_id != source_task.task_id:
            raise ValueError("contextual execution-attempt task ID must match its source task")
        return self


class ContextualBaselineExecutionAttemptSet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineExecutionAttemptSetFormatIdentity
    source_suite: InstanceOf[BenchmarkSuite]
    task_attempts: tuple[InstanceOf[ContextualBaselineTaskExecutionAttempt], ...] = Field(
        min_length=1
    )

    @model_validator(mode="after")
    def validate_set(self) -> ContextualBaselineExecutionAttemptSet:
        if self.format_identity != CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1:
            raise ValueError("contextual attempt set requires the supported identity")
        _validate_suite(self.source_suite)
        suite_ids = tuple(task.task_id for task in self.source_suite.tasks)
        attempt_ids = tuple(attempt.task_id for attempt in self.task_attempts)
        if len(set(attempt_ids)) != len(attempt_ids):
            raise ValueError("contextual attempt set task IDs must be unique")
        if set(attempt_ids).difference(suite_ids):
            raise ValueError("contextual attempt set contains unknown task IDs")
        if set(suite_ids).difference(attempt_ids):
            raise ValueError("contextual attempt set is missing suite task IDs")
        by_id = {attempt.task_id: attempt for attempt in self.task_attempts}
        canonical = tuple(by_id[task_id] for task_id in suite_ids)
        for task, attempt in zip(self.source_suite.tasks, canonical, strict=True):
            validate_canonical_contextual_baseline_execution_attempt(attempt)
            _validate_source_chain(self.source_suite, task, attempt.invocation_result)
        object.__setattr__(self, "task_attempts", canonical)
        return self


def validate_canonical_contextual_baseline_execution_attempt(
    attempt: ContextualBaselineTaskExecutionAttempt,
) -> None:
    result = attempt.invocation_result
    preparation = result.source_run_specification.source_preparation
    task_preparation = preparation.source_preparation
    decoding = task_preparation.source_load_result.decoding_result
    if not isinstance(decoding, BenchmarkSuiteJsonDecodingSuccess):
        raise ValueError("contextual attempt requires successful suite decoding")
    matching = tuple(task for task in decoding.suite.tasks if task.task_id == attempt.task_id)
    if len(matching) != 1 or task_preparation.selected_task is not matching[0]:
        raise ValueError("contextual attempt must preserve its matching supplied suite task")
    _validate_source_chain(decoding.suite, matching[0], result)


def _validate_source_chain(
    source_suite: BenchmarkSuite,
    suite_task: BenchmarkTask,
    result: ContextualBaselineExecutionAttempt,
) -> None:
    expected_outcome = (
        ContextualBaselineInvocationOutcome.SUCCEEDED
        if isinstance(result, ContextualBaselineInvocationSuccess)
        else ContextualBaselineInvocationOutcome.FAILED
    )
    if (
        result.format_identity != CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1
        or result.outcome is not expected_outcome
    ):
        raise ValueError("contextual attempt requires a canonical invocation result")
    if isinstance(result, ContextualBaselineInvocationSuccess) and (
        not isinstance(result.output_text, str) or not result.output_text
    ):
        raise ValueError("contextual attempt requires a canonical invocation result")
    specification = result.source_run_specification
    if (
        specification.format_identity != CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1
        or specification.outcome is not ContextualBaselineRunSpecificationOutcome.SUCCEEDED
    ):
        raise ValueError("contextual attempt requires a canonical run specification")
    preparation = specification.source_preparation
    task_preparation = preparation.source_preparation
    expected_baseline = {
        AgentsMdBaselineInputPreparationSuccess: BenchmarkBaselineIdentity.AGENTS_MD,
        ManualFilesBaselineInputPreparationSuccess: (
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
        ),
        SmcContextBaselineInputPreparationSuccess: BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    }[type(preparation)]
    if task_preparation.baseline_identity is not expected_baseline:
        raise ValueError("contextual attempt preparation has the wrong baseline identity")
    if (
        specification.runner_configuration != QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
        or specification.system_prompt != preparation.baseline_input
        or specification.messages
        != (
            ContextualInvocationMessage(
                role=ContextualInvocationMessageRole.SYSTEM,
                content=preparation.baseline_input,
            ),
            ContextualInvocationMessage(
                role=ContextualInvocationMessageRole.USER,
                content=task_preparation.selected_task.prompt,
            ),
        )
    ):
        raise ValueError("contextual attempt requires a canonical run specification")
    _validate_preparation(preparation)
    if (
        task_preparation.format_identity != CANONICAL_BENCHMARK_TASK_PREPARATION_V1
        or task_preparation.outcome is not BenchmarkTaskPreparationOutcome.SUCCEEDED
    ):
        raise ValueError("contextual attempt requires canonical task preparation")
    if task_preparation.selected_task is not suite_task:
        raise ValueError("contextual attempt must preserve the matching supplied suite task")
    decoding = task_preparation.source_load_result.decoding_result
    load = task_preparation.source_load_result
    if (
        load.loader_identity != CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1
        or load.outcome is not BenchmarkSuiteJsonLoadOutcome.SUCCEEDED
        or not isinstance(decoding, BenchmarkSuiteJsonDecodingSuccess)
        or decoding.decoder_identity != CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1
        or decoding.outcome is not BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED
        or load.document_bytes != decoding.document_bytes
        or decoding.suite is not source_suite
    ):
        raise ValueError("contextual attempt source chain must preserve the supplied suite")


def _validate_preparation(preparation: ContextualBaselinePreparation) -> None:
    if isinstance(preparation, AgentsMdBaselineInputPreparationSuccess):
        if (
            preparation.format_identity != CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1
            or preparation.outcome is not AgentsMdBaselineInputPreparationOutcome.SUCCEEDED
            or preparation.baseline_input != preparation.document_bytes.decode("utf-8")
            or preparation.repository_revision
            != preparation.source_preparation.selected_task.repository_version
        ):
            raise ValueError("contextual attempt requires canonical AGENTS.md preparation")
    elif isinstance(preparation, ManualFilesBaselineInputPreparationSuccess):
        if (
            preparation.format_identity != CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1
            or preparation.outcome is not ManualFilesBaselineInputPreparationOutcome.SUCCEEDED
            or preparation.baseline_input
            != canonical_manual_files_context_json_text(preparation.selected_files)
        ):
            raise ValueError("contextual attempt requires canonical manual-files preparation")
    elif (
        preparation.format_identity != CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1
        or preparation.outcome is not SmcContextBaselineInputPreparationOutcome.SUCCEEDED
        or preparation.baseline_input
        != preparation.source_context_accounting.source_rendered_context.text
    ):
        raise ValueError("contextual attempt requires canonical SMC context preparation")


def _validate_suite(suite: BenchmarkSuite) -> None:
    if suite.format_identity != CANONICAL_BENCHMARK_SUITE_V1:
        raise ValueError("contextual attempt set requires a canonical suite")
    task_ids = tuple(task.task_id for task in suite.tasks)
    if (
        len(set(task_ids)) != len(task_ids)
        or task_ids != tuple(sorted(task_ids))
        or any(task.format_identity != CANONICAL_BENCHMARK_TASK_V1 for task in suite.tasks)
    ):
        raise ValueError("contextual attempt set requires canonical suite tasks")
