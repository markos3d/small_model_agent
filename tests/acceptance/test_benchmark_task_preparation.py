import json
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
PREPARATION_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-task-preparation-v1.json"


def test_versioned_single_task_baseline_preparation_contract() -> None:
    expected = json.loads(PREPARATION_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)

    result = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        expected["selected_task"]["task_id"],
        BenchmarkBaselineIdentity(expected["baseline_identity"]),
    )

    assert isinstance(result, BenchmarkTaskPreparationSuccess)
    assert result.format_identity.model_dump(mode="json") == expected["format_identity"]
    assert result.outcome == expected["outcome"]
    assert result.baseline_identity == expected["baseline_identity"]
    assert result.selected_task.model_dump(mode="json") == expected["selected_task"]
    assert result.source_load_result is load_result
    assert result.source_load_result.document_bytes == document_bytes_before
    assert result.source_load_result.decoding_result.suite.tasks[0] is result.selected_task
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
