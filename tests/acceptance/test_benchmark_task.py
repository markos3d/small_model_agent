import json
from pathlib import Path

from smc.domain.benchmark_task import BenchmarkTask

EXPECTED = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-task-v1.json"


def test_versioned_benchmark_task_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))

    task = BenchmarkTask.model_validate(expected["task"])

    assert task.model_dump(mode="json") == expected["task"]
