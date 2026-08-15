import json
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationSuccess,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
INPUT_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-baseline-input-preparation-v1.json"


def test_versioned_user_prompt_only_baseline_input_preparation_contract() -> None:
    expected = json.loads(INPUT_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        expected["task_id"],
        BenchmarkBaselineIdentity(expected["baseline_identity"]),
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)

    result = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(preparation)

    assert isinstance(result, UserPromptOnlyBaselineInputPreparationSuccess)
    assert result.format_identity.model_dump(mode="json") == expected["format_identity"]
    assert result.outcome == expected["outcome"]
    assert result.source_preparation is preparation
    assert result.source_preparation.baseline_identity == expected["baseline_identity"]
    assert result.source_preparation.selected_task.task_id == expected["task_id"]
    assert result.baseline_input == expected["baseline_input"]
    assert result.baseline_input == result.source_preparation.selected_task.prompt
    assert result.source_preparation.source_load_result is load_result
    assert result.source_preparation.source_load_result.document_bytes == document_bytes_before
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
