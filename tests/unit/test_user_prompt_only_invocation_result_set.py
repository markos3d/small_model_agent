from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_invocation_result_set import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
    UserPromptOnlyInvocationResultSet,
    UserPromptOnlyInvocationResultSetFormatIdentity,
    UserPromptOnlyTaskInvocationResult,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    ModelCheckpointIdentity,
    UserPromptOnlyRunSpecificationSuccess,
)
from tests.unit.test_prepare_user_prompt_only_run_specification import _load


def _results() -> tuple[
    BenchmarkSuite,
    UserPromptOnlyInvocationSuccess,
    UserPromptOnlyInvocationSuccess,
]:
    load_result = _load()
    decoding_result = load_result.decoding_result
    assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)

    results: list[UserPromptOnlyInvocationSuccess] = []
    for task in decoding_result.suite.tasks:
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
        results.append(
            UserPromptOnlyInvocationSuccess(
                format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
                outcome=UserPromptOnlyInvocationOutcome.SUCCEEDED,
                source_run_specification=run_specification,
                output_text=f"Result for {task.task_id}.",
            )
        )
    return decoding_result.suite, results[0], results[1]


def _binding(result: UserPromptOnlyInvocationSuccess) -> UserPromptOnlyTaskInvocationResult:
    task_id = (
        result.source_run_specification.source_preparation.source_preparation.selected_task.task_id
    )
    return UserPromptOnlyTaskInvocationResult(task_id=task_id, invocation_result=result)


def test_set_is_immutable_canonical_and_preserves_the_complete_source_chains() -> None:
    suite, first_result, second_result = _results()
    first_binding = _binding(first_result)
    second_binding = _binding(second_result)

    result_set = UserPromptOnlyInvocationResultSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
        source_suite=suite,
        task_results=(second_binding, first_binding),
    )

    assert result_set.source_suite is suite
    assert result_set.task_results == (first_binding, second_binding)
    assert result_set.task_results[0] is first_binding
    assert result_set.task_results[0].invocation_result is first_result
    assert result_set.task_results[1].invocation_result is second_result
    for suite_task, binding in zip(suite.tasks, result_set.task_results, strict=True):
        result = binding.invocation_result
        run_specification = result.source_run_specification
        baseline_preparation = run_specification.source_preparation
        task_preparation = baseline_preparation.source_preparation
        load_result = task_preparation.source_load_result
        decoding_result = load_result.decoding_result
        assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
        assert task_preparation.selected_task is suite_task
        assert task_preparation.selected_task.expected_evidence is suite_task.expected_evidence
        assert decoding_result.suite is suite
        assert load_result.decoding_result is decoding_result
        assert load_result.document_bytes is decoding_result.document_bytes
        assert run_specification.runner_configuration is (
            QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
        )
    with pytest.raises(ValidationError):
        result_set.task_results = ()


def test_set_rejects_duplicate_missing_and_unknown_task_ids() -> None:
    suite, first_result, second_result = _results()
    first = _binding(first_result)
    second = _binding(second_result)
    duplicate = first.model_copy()
    unknown = second.model_copy(update={"task_id": "unknown-task"})

    with pytest.raises(ValidationError, match="task IDs must be unique"):
        UserPromptOnlyInvocationResultSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
            source_suite=suite,
            task_results=(first, duplicate),
        )
    with pytest.raises(ValidationError, match="missing suite task IDs"):
        UserPromptOnlyInvocationResultSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
            source_suite=suite,
            task_results=(first,),
        )
    with pytest.raises(ValidationError, match="unknown task IDs"):
        UserPromptOnlyInvocationResultSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
            source_suite=suite,
            task_results=(first, unknown),
        )


def test_set_rejects_mismatched_or_disconnected_source_evidence() -> None:
    suite, first_result, second_result = _results()
    first = _binding(first_result)
    second = _binding(second_result)

    with pytest.raises(ValidationError, match="binding task ID must match its source task"):
        UserPromptOnlyTaskInvocationResult(
            task_id=first.task_id,
            invocation_result=second_result,
        )

    with pytest.raises(ValidationError, match="preserve the matching supplied suite task"):
        UserPromptOnlyInvocationResultSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
            source_suite=suite.model_copy(deep=True),
            task_results=(first, second),
        )

    disconnected_result = first_result.model_copy(deep=True)
    with pytest.raises(ValidationError, match="preserve the matching supplied suite task"):
        UserPromptOnlyInvocationResultSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
            source_suite=suite,
            task_results=(_binding(disconnected_result), second),
        )


def test_set_rejects_failures_and_noncanonical_checkpoint_or_format() -> None:
    suite, first_result, second_result = _results()
    first_run_specification = first_result.source_run_specification
    failure = UserPromptOnlyInvocationFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
        outcome=UserPromptOnlyInvocationOutcome.FAILED,
        reason=UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION,
        source_run_specification=first_run_specification,
    )
    with pytest.raises(ValidationError):
        UserPromptOnlyTaskInvocationResult.model_validate(
            {"task_id": suite.tasks[0].task_id, "invocation_result": failure}
        )

    wrong_configuration = first_run_specification.runner_configuration.model_copy(
        update={
            "model_checkpoint": ModelCheckpointIdentity(
                repository_id="unsloth/Qwen3.8-27B-NVFP4",
                revision="0" * 40,
            )
        }
    )
    wrong_run_specification = first_run_specification.model_copy(
        update={"runner_configuration": wrong_configuration}
    )
    wrong_result = first_result.model_copy(
        update={"source_run_specification": wrong_run_specification}
    )
    with pytest.raises(ValidationError, match="canonical Qwen3.8 run specifications"):
        UserPromptOnlyInvocationResultSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
            source_suite=suite,
            task_results=(_binding(wrong_result), _binding(second_result)),
        )

    with pytest.raises(ValidationError, match="supported format identity"):
        UserPromptOnlyInvocationResultSet(
            format_identity=UserPromptOnlyInvocationResultSetFormatIdentity(
                name="canonical_user_prompt_only_invocation_result_set",
                version=2,
            ),
            source_suite=suite,
            task_results=(_binding(first_result), _binding(second_result)),
        )
