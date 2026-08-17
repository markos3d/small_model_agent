import json
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.execute_user_prompt_only_run import UserPromptOnlyRunExecutor
from smc.application.ports.user_prompt_only_runner import UserPromptOnlyRunnerResponse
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
from smc.domain.user_prompt_only_invocation_result import UserPromptOnlyInvocationSuccess
from smc.domain.user_prompt_only_invocation_result_set import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
    UserPromptOnlyInvocationResultSet,
    UserPromptOnlyTaskInvocationResult,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
RESULT_SET_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-invocation-result-set-v1.json"


class RecordingDeterministicRunner:
    def __init__(self) -> None:
        self.invocations: list[UserPromptOnlyRunSpecificationSuccess] = []

    def invoke(
        self,
        run_specification: UserPromptOnlyRunSpecificationSuccess,
    ) -> UserPromptOnlyRunnerResponse:
        self.invocations.append(run_specification)
        task_id = run_specification.source_preparation.source_preparation.selected_task.task_id
        return UserPromptOnlyRunnerResponse(
            run_specification,
            f"A deterministic {task_id} response.",
        )


def test_versioned_user_prompt_only_invocation_result_set_contract() -> None:
    expected = json.loads(RESULT_SET_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    decoding_result = load_result.decoding_result
    assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
    suite = decoding_result.suite
    runner = RecordingDeterministicRunner()

    bindings: list[UserPromptOnlyTaskInvocationResult] = []
    for task in reversed(suite.tasks):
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
        invocation_result = UserPromptOnlyRunExecutor(runner).execute(run_specification)
        assert isinstance(invocation_result, UserPromptOnlyInvocationSuccess)
        bindings.append(
            UserPromptOnlyTaskInvocationResult(
                task_id=task.task_id,
                invocation_result=invocation_result,
            )
        )

    invocation_count_before_set = len(runner.invocations)
    result_set = UserPromptOnlyInvocationResultSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_SET_V1,
        source_suite=suite,
        task_results=tuple(bindings),
    )

    assert len(runner.invocations) == invocation_count_before_set
    assert result_set.format_identity.model_dump(mode="json") == expected["format_identity"]
    assert result_set.source_suite is suite
    assert result_set.source_suite.suite_id == expected["suite_id"]
    assert [
        {
            "task_id": binding.task_id,
            "output_text": binding.invocation_result.output_text,
        }
        for binding in result_set.task_results
    ] == expected["task_results"]
    for task, binding in zip(suite.tasks, result_set.task_results, strict=True):
        run_specification = binding.invocation_result.source_run_specification
        task_preparation = run_specification.source_preparation.source_preparation
        assert task_preparation.selected_task is task
        assert task_preparation.source_load_result is load_result
        assert task_preparation.source_load_result.document_bytes == document_bytes_before
        assert (
            run_specification.runner_configuration.model_checkpoint.model_dump(mode="json")
            == (expected["model_checkpoint"])
        )
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
