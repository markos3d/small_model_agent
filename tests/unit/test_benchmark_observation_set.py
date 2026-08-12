import pytest
from pydantic import ValidationError

from smc.domain.benchmark_observation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
    BenchmarkRetrievalObservationSet,
    BenchmarkTaskRetrievalObservation,
)
from smc.domain.benchmark_retrieval import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
    BenchmarkRetrievalObservation,
)
from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _task(task_id: str) -> BenchmarkTask:
    return BenchmarkTask(
        format_identity=CANONICAL_BENCHMARK_TASK_V1,
        task_id=task_id,
        category=BenchmarkTaskCategory.BUG_INVESTIGATION,
        prompt=f"Investigate {task_id}.",
        repository_version=f"commit-{task_id}",
        expected_evidence=BenchmarkExpectedEvidence(
            required_artifact_paths=(f"src/{task_id}.ts",),
            forbidden_artifact_paths=(f"fixtures/{task_id}.mock.ts",),
            required_knowledge_ids=(f"RULE-{task_id}",),
            required_pattern_ids=(f"pattern-{task_id}",),
        ),
    )


def _observation(path: str) -> BenchmarkRetrievalObservation:
    return BenchmarkRetrievalObservation(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
        artifact_paths=(path,),
        knowledge_ids=(),
        approved_pattern_ids=(),
    )


def _suite() -> tuple[BenchmarkSuite, BenchmarkTask, BenchmarkTask]:
    first = _task("task-a")
    second = _task("task-b")
    return (
        BenchmarkSuite(
            format_identity=CANONICAL_BENCHMARK_SUITE_V1,
            suite_id="phase5-core",
            tasks=(second, first),
        ),
        first,
        second,
    )


def test_observation_set_is_immutable_canonical_and_preserves_all_sources() -> None:
    suite, first_task, second_task = _suite()
    first_observation = _observation("src/task-a.ts")
    second_observation = _observation("src/task-b.ts")
    first_binding = BenchmarkTaskRetrievalObservation(
        task_id="task-a",
        observation=first_observation,
    )
    second_binding = BenchmarkTaskRetrievalObservation(
        task_id="task-b",
        observation=second_observation,
    )

    observation_set = BenchmarkRetrievalObservationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
        source_suite=suite,
        task_observations=(second_binding, first_binding),
    )

    assert observation_set.source_suite is suite
    assert observation_set.source_suite.tasks == (first_task, second_task)
    assert observation_set.source_suite.tasks[0] is first_task
    assert observation_set.source_suite.tasks[0].expected_evidence is first_task.expected_evidence
    assert observation_set.source_suite.tasks[1].repository_version == "commit-task-b"
    assert observation_set.task_observations == (first_binding, second_binding)
    assert observation_set.task_observations[0] is first_binding
    assert observation_set.task_observations[0].observation is first_observation
    assert observation_set.task_observations[1].observation is second_observation
    with pytest.raises(ValidationError):
        observation_set.task_observations = ()


def test_observation_set_requires_unique_exact_suite_task_coverage() -> None:
    suite, _, _ = _suite()
    first = BenchmarkTaskRetrievalObservation(
        task_id="task-a",
        observation=_observation("src/task-a.ts"),
    )
    duplicate = BenchmarkTaskRetrievalObservation(
        task_id="task-a",
        observation=_observation("src/other-task-a.ts"),
    )
    unknown = BenchmarkTaskRetrievalObservation(
        task_id="task-c",
        observation=_observation("src/task-c.ts"),
    )

    with pytest.raises(ValidationError, match="task IDs must be unique"):
        BenchmarkRetrievalObservationSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
            source_suite=suite,
            task_observations=(first, duplicate),
        )
    with pytest.raises(ValidationError, match="cover suite task IDs exactly once"):
        BenchmarkRetrievalObservationSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
            source_suite=suite,
            task_observations=(first,),
        )
    with pytest.raises(ValidationError, match="cover suite task IDs exactly once"):
        BenchmarkRetrievalObservationSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
            source_suite=suite,
            task_observations=(first, unknown),
        )


def test_observation_set_rejects_unknown_format_invalid_binding_and_extra_fields() -> None:
    suite, _, _ = _suite()
    bindings = tuple(
        BenchmarkTaskRetrievalObservation(
            task_id=task.task_id,
            observation=_observation(f"src/{task.task_id}.ts"),
        )
        for task in suite.tasks
    )
    values = {
        "format_identity": CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
        "source_suite": suite,
        "task_observations": bindings,
    }

    with pytest.raises(ValidationError, match="supported format identity"):
        BenchmarkRetrievalObservationSet.model_validate(
            {
                **values,
                "format_identity": {
                    "name": "canonical_benchmark_retrieval_observation_set",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError):
        BenchmarkTaskRetrievalObservation(task_id="bad task", observation=bindings[0].observation)
    with pytest.raises(ValidationError):
        BenchmarkRetrievalObservationSet.model_validate({**values, "unknown": "rejected"})
