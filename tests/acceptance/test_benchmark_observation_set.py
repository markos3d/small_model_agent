import json
from pathlib import Path

from smc.domain.benchmark_observation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
    BenchmarkRetrievalObservationSet,
    BenchmarkTaskRetrievalObservation,
)
from smc.domain.benchmark_retrieval import BenchmarkRetrievalObservation
from smc.domain.benchmark_suite import BenchmarkSuite

EXPECTED = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-observation-set-v1.json"


def test_versioned_in_memory_benchmark_retrieval_observation_set_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    suite = BenchmarkSuite.model_validate(expected["suite"])
    observations = tuple(
        BenchmarkRetrievalObservation.model_validate(value["observation"])
        for value in expected["task_observations"]
    )
    supplied = tuple(
        BenchmarkTaskRetrievalObservation(
            task_id=value["task_id"],
            observation=observation,
        )
        for value, observation in zip(expected["task_observations"], observations, strict=True)
    )

    observation_set = BenchmarkRetrievalObservationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
        source_suite=suite,
        task_observations=tuple(reversed(supplied)),
    )

    assert observation_set.source_suite is suite
    assert all(
        actual is supplied_task
        for actual, supplied_task in zip(
            observation_set.source_suite.tasks,
            suite.tasks,
            strict=True,
        )
    )
    assert all(
        actual is supplied_binding
        for actual, supplied_binding in zip(
            observation_set.task_observations,
            supplied,
            strict=True,
        )
    )
    assert all(
        actual.observation is observation
        for actual, observation in zip(
            observation_set.task_observations,
            observations,
            strict=True,
        )
    )
    assert observation_set.model_dump(mode="json") == expected["observation_set"]
