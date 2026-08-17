import json
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttemptSet,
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
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
ATTEMPT_SET_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-execution-attempt-set-v1.json"


def test_versioned_user_prompt_only_execution_attempt_set_contract() -> None:
    expected = json.loads(ATTEMPT_SET_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    decoding_result = load_result.decoding_result
    assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
    suite = decoding_result.suite

    attempts: list[UserPromptOnlyTaskExecutionAttempt] = []
    for index, task in enumerate(reversed(suite.tasks)):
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
        invocation_result: UserPromptOnlyInvocationSuccess | UserPromptOnlyInvocationFailure
        if index == 0:
            invocation_result = UserPromptOnlyInvocationFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
                outcome=UserPromptOnlyInvocationOutcome.FAILED,
                reason=UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION,
                source_run_specification=run_specification,
            )
        else:
            invocation_result = UserPromptOnlyInvocationSuccess(
                format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
                outcome=UserPromptOnlyInvocationOutcome.SUCCEEDED,
                source_run_specification=run_specification,
                output_text=f"A deterministic {task.task_id} response.",
            )
        attempts.append(
            UserPromptOnlyTaskExecutionAttempt(
                task_id=task.task_id,
                invocation_result=invocation_result,
            )
        )

    attempt_set = UserPromptOnlyExecutionAttemptSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
        source_suite=suite,
        task_attempts=tuple(attempts),
    )

    assert attempt_set.format_identity.model_dump(mode="json") == expected["format_identity"]
    assert attempt_set.source_suite is suite
    assert attempt_set.source_suite.suite_id == expected["suite_id"]
    assert [
        {
            "task_id": attempt.task_id,
            "outcome": attempt.invocation_result.outcome,
            **(
                {"output_text": attempt.invocation_result.output_text}
                if isinstance(attempt.invocation_result, UserPromptOnlyInvocationSuccess)
                else {"reason": attempt.invocation_result.reason}
            ),
        }
        for attempt in attempt_set.task_attempts
    ] == expected["task_attempts"]
    for task, attempt in zip(suite.tasks, attempt_set.task_attempts, strict=True):
        run_specification = attempt.invocation_result.source_run_specification
        task_preparation = run_specification.source_preparation.source_preparation
        assert task_preparation.selected_task is task
        assert task_preparation.source_load_result is load_result
        assert task_preparation.source_load_result.document_bytes == document_bytes_before
        assert (
            run_specification.runner_configuration.model_checkpoint.model_dump(mode="json")
            == (expected["model_checkpoint"])
        )
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
