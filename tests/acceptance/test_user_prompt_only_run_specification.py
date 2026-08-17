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
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
RUN_SPEC_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-run-specification-v1.json"


def test_versioned_user_prompt_only_run_specification_contract() -> None:
    expected = json.loads(RUN_SPEC_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    task_preparation = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        expected["task_id"],
        BenchmarkBaselineIdentity(expected["baseline_identity"]),
    )
    assert isinstance(task_preparation, BenchmarkTaskPreparationSuccess)
    baseline_input = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(task_preparation)
    assert isinstance(baseline_input, UserPromptOnlyBaselineInputPreparationSuccess)

    result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        baseline_input,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, UserPromptOnlyRunSpecificationSuccess)
    assert result.format_identity.model_dump(mode="json") == expected["format_identity"]
    assert result.outcome == expected["outcome"]
    assert result.source_preparation is baseline_input
    assert result.runner_configuration.model_dump(mode="json") == expected["runner_configuration"]
    assert result.system_prompt == expected["system_prompt"]
    assert [message.model_dump(mode="json") for message in result.messages] == expected["messages"]
    assert result.messages[0].content == result.source_preparation.baseline_input
    assert result.source_preparation.source_preparation is task_preparation
    assert result.source_preparation.source_preparation.source_load_result is load_result
    assert result.source_preparation.source_preparation.source_load_result.document_bytes == (
        document_bytes_before
    )
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
