from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttemptSet,
    UserPromptOnlyExecutionAttemptSetFormatIdentity,
    UserPromptOnlyTaskExecutionAttempt,
)
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    ModelCheckpointIdentity,
)
from tests.unit.test_user_prompt_only_invocation_result_set import _results


def _attempts() -> tuple[
    BenchmarkSuite,
    UserPromptOnlyInvocationSuccess,
    UserPromptOnlyInvocationFailure,
]:
    suite, success, second_success = _results()
    failure = UserPromptOnlyInvocationFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
        outcome=UserPromptOnlyInvocationOutcome.FAILED,
        reason=UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION,
        source_run_specification=second_success.source_run_specification,
    )
    return suite, success, failure


def _binding(
    result: UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure,
) -> UserPromptOnlyTaskExecutionAttempt:
    task_id = (
        result.source_run_specification.source_preparation.source_preparation.selected_task.task_id
    )
    return UserPromptOnlyTaskExecutionAttempt(task_id=task_id, invocation_result=result)


def test_set_preserves_success_and_failure_attempts_in_canonical_task_order() -> None:
    suite, success, failure = _attempts()
    success_attempt = _binding(success)
    failure_attempt = _binding(failure)

    attempt_set = UserPromptOnlyExecutionAttemptSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
        source_suite=suite,
        task_attempts=(failure_attempt, success_attempt),
    )

    assert attempt_set.source_suite is suite
    assert attempt_set.task_attempts == (success_attempt, failure_attempt)
    assert attempt_set.task_attempts[0] is success_attempt
    assert attempt_set.task_attempts[0].invocation_result is success
    assert attempt_set.task_attempts[1] is failure_attempt
    assert attempt_set.task_attempts[1].invocation_result is failure
    for suite_task, attempt in zip(suite.tasks, attempt_set.task_attempts, strict=True):
        run_specification = attempt.invocation_result.source_run_specification
        task_preparation = run_specification.source_preparation.source_preparation
        load_result = task_preparation.source_load_result
        decoding_result = load_result.decoding_result
        assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
        assert task_preparation.selected_task is suite_task
        assert task_preparation.selected_task.expected_evidence is suite_task.expected_evidence
        assert decoding_result.suite is suite
        assert load_result.decoding_result is decoding_result
        assert load_result.document_bytes is decoding_result.document_bytes
    with pytest.raises(ValidationError):
        attempt_set.task_attempts = ()


def test_set_rejects_duplicate_missing_and_unknown_task_ids() -> None:
    suite, success, failure = _attempts()
    first = _binding(success)
    second = _binding(failure)

    with pytest.raises(ValidationError, match="task IDs must be unique"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=(first, first.model_copy()),
        )
    with pytest.raises(ValidationError, match="missing suite task IDs"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=(first,),
        )
    with pytest.raises(ValidationError, match="unknown task IDs"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=(first, second.model_copy(update={"task_id": "unknown-task"})),
        )


def test_set_rejects_mismatched_or_disconnected_evidence() -> None:
    suite, success, failure = _attempts()
    first = _binding(success)
    second = _binding(failure)

    with pytest.raises(ValidationError, match="task ID must match its source task"):
        UserPromptOnlyTaskExecutionAttempt(
            task_id=first.task_id,
            invocation_result=failure,
        )
    with pytest.raises(ValidationError, match="preserve the matching supplied suite task"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite.model_copy(deep=True),
            task_attempts=(first, second),
        )

    disconnected_success = success.model_copy(deep=True)
    with pytest.raises(ValidationError, match="preserve the matching supplied suite task"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=(_binding(disconnected_success), second),
        )


def test_set_rejects_upstream_noncanonical_and_unversioned_evidence() -> None:
    suite, success, failure = _attempts()
    with pytest.raises(ValidationError):
        UserPromptOnlyTaskExecutionAttempt.model_validate(
            {
                "task_id": suite.tasks[0].task_id,
                "invocation_result": success.source_run_specification.source_preparation,
            }
        )

    run_specification = success.source_run_specification
    wrong_configuration = run_specification.runner_configuration.model_copy(
        update={
            "model_checkpoint": ModelCheckpointIdentity(
                repository_id="unsloth/Qwen3.8-27B-NVFP4",
                revision="0" * 40,
            )
        }
    )
    wrong_success = success.model_copy(
        update={
            "source_run_specification": run_specification.model_copy(
                update={"runner_configuration": wrong_configuration}
            )
        }
    )
    with pytest.raises(ValidationError, match="canonical Qwen3.8 run specifications"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=(_binding(wrong_success), _binding(failure)),
        )

    empty_success = success.model_copy(update={"output_text": ""})
    with pytest.raises(ValidationError, match="canonical invocation results"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=suite,
            task_attempts=(_binding(empty_success), _binding(failure)),
        )

    noncanonical_suite = suite.model_copy(update={"tasks": tuple(reversed(suite.tasks))})
    with pytest.raises(ValidationError, match="canonical suite tasks"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
            source_suite=noncanonical_suite,
            task_attempts=(_binding(success), _binding(failure)),
        )

    with pytest.raises(ValidationError, match="supported format identity"):
        UserPromptOnlyExecutionAttemptSet(
            format_identity=UserPromptOnlyExecutionAttemptSetFormatIdentity(
                name="canonical_user_prompt_only_execution_attempt_set",
                version=2,
            ),
            source_suite=suite,
            task_attempts=(_binding(success), _binding(failure)),
        )
