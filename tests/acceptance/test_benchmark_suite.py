import json
from pathlib import Path

from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_task import BenchmarkTask

EXPECTED = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-v1.json"


def test_versioned_in_memory_benchmark_suite_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    tasks = tuple(BenchmarkTask.model_validate(value) for value in expected["tasks"])

    suite = BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id=expected["suite"]["suite_id"],
        tasks=tuple(reversed(tasks)),
    )

    assert suite.tasks == tasks
    assert all(actual is supplied for actual, supplied in zip(suite.tasks, tasks, strict=True))
    assert suite.model_dump(mode="json") == expected["suite"]
