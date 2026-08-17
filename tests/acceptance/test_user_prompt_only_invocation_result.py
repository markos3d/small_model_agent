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
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.user_prompt_only_invocation_result import UserPromptOnlyInvocationSuccess
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
RESULT_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-invocation-result-v1.json"


class CanonicalDeterministicTestRunner:
    def __init__(self, output_text: str) -> None:
        self._output_text = output_text

    def invoke(
        self,
        run_specification: UserPromptOnlyRunSpecificationSuccess,
    ) -> UserPromptOnlyRunnerResponse:
        return UserPromptOnlyRunnerResponse(run_specification, self._output_text)


def test_versioned_user_prompt_only_invocation_result_contract() -> None:
    expected = json.loads(RESULT_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    task_preparation = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        expected["task_id"],
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    baseline_input = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(task_preparation)
    run_specification = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        baseline_input,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(run_specification, UserPromptOnlyRunSpecificationSuccess)

    result = UserPromptOnlyRunExecutor(
        CanonicalDeterministicTestRunner(expected["output_text"])
    ).execute(run_specification)

    assert isinstance(result, UserPromptOnlyInvocationSuccess)
    assert result.format_identity.model_dump(mode="json") == expected["format_identity"]
    assert result.outcome == expected["outcome"]
    assert result.output_text == expected["output_text"]
    assert result.source_run_specification is run_specification
    assert result.source_run_specification.source_preparation is baseline_input
    assert result.source_run_specification.source_preparation.source_preparation is (
        task_preparation
    )
    assert task_preparation.source_load_result is load_result
    assert load_result.document_bytes == document_bytes_before
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
