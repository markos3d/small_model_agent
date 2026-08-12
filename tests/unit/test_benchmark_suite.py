import pytest
from pydantic import ValidationError

from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _task(task_id: str, repository_version: str, required_path: str) -> BenchmarkTask:
    return BenchmarkTask(
        format_identity=CANONICAL_BENCHMARK_TASK_V1,
        task_id=task_id,
        category=BenchmarkTaskCategory.CROSS_STACK_FEATURE,
        prompt=f"Implement {task_id}.",
        repository_version=repository_version,
        expected_evidence=BenchmarkExpectedEvidence(
            required_artifact_paths=(required_path,),
            forbidden_artifact_paths=(f"fixtures/{task_id}.mock.ts",),
            required_knowledge_ids=(f"RULE-{task_id}",),
            required_pattern_ids=(f"pattern-{task_id}",),
        ),
    )


def test_suite_is_immutable_and_orders_supplied_tasks_by_stable_task_id() -> None:
    second = _task("task-b", "commit-b", "src/task-b.ts")
    first = _task("task-a", "commit-a", "src/task-a.ts")

    suite = BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id="phase5-core",
        tasks=(second, first),
    )

    assert suite.tasks == (first, second)
    assert suite.tasks[0] is first
    assert suite.tasks[1] is second
    assert suite.tasks[0].repository_version == "commit-a"
    assert suite.tasks[0].expected_evidence is first.expected_evidence
    assert suite.tasks[1].repository_version == "commit-b"
    assert suite.tasks[1].expected_evidence is second.expected_evidence
    with pytest.raises(ValidationError):
        suite.tasks = ()


def test_suite_requires_non_empty_membership_and_unique_task_ids() -> None:
    with pytest.raises(ValidationError):
        BenchmarkSuite(
            format_identity=CANONICAL_BENCHMARK_SUITE_V1,
            suite_id="phase5-core",
            tasks=(),
        )

    task = _task("task-a", "commit-a", "src/task-a.ts")
    duplicate = _task("task-a", "commit-b", "src/other-task-a.ts")
    with pytest.raises(ValidationError, match="task IDs must be unique"):
        BenchmarkSuite(
            format_identity=CANONICAL_BENCHMARK_SUITE_V1,
            suite_id="phase5-core",
            tasks=(task, duplicate),
        )


def test_suite_rejects_unknown_format_invalid_identity_and_extra_fields() -> None:
    task = _task("task-a", "commit-a", "src/task-a.ts")
    values = {
        "format_identity": CANONICAL_BENCHMARK_SUITE_V1,
        "suite_id": "phase5-core",
        "tasks": (task,),
    }

    with pytest.raises(ValidationError, match="supported format identity"):
        BenchmarkSuite.model_validate(
            {
                **values,
                "format_identity": {"name": "canonical_benchmark_suite", "version": 2},
            }
        )
    with pytest.raises(ValidationError):
        BenchmarkSuite.model_validate({**values, "suite_id": "phase 5"})
    with pytest.raises(ValidationError):
        BenchmarkSuite.model_validate({**values, "unknown": "rejected"})
