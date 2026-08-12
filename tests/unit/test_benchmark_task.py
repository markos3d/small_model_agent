import pytest
from pydantic import ValidationError

from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _expected_evidence() -> BenchmarkExpectedEvidence:
    return BenchmarkExpectedEvidence(
        required_artifact_paths=("src/customer.service.ts", "src/customer.component.ts"),
        forbidden_artifact_paths=("src/customer.stories.ts", "src/customer.mock.ts"),
        required_knowledge_ids=("RULE-2", "RULE-1"),
        required_pattern_ids=("customer-table",),
    )


def _task() -> BenchmarkTask:
    return BenchmarkTask(
        format_identity=CANONICAL_BENCHMARK_TASK_V1,
        task_id="customer-filtering",
        category=BenchmarkTaskCategory.CROSS_STACK_FEATURE,
        prompt="Add server-side filtering to the customer table.",
        repository_version="abc123",
        expected_evidence=_expected_evidence(),
    )


def test_benchmark_task_is_immutable_and_normalizes_expected_evidence() -> None:
    task = _task()

    assert task.expected_evidence.required_artifact_paths == (
        "src/customer.component.ts",
        "src/customer.service.ts",
    )
    assert task.expected_evidence.forbidden_artifact_paths == (
        "src/customer.mock.ts",
        "src/customer.stories.ts",
    )
    assert task.expected_evidence.required_knowledge_ids == ("RULE-1", "RULE-2")
    with pytest.raises(ValidationError):
        task.prompt = "changed"


def test_expected_evidence_requires_ground_truth_and_disjoint_artifact_sets() -> None:
    with pytest.raises(ValidationError):
        BenchmarkExpectedEvidence(required_artifact_paths=())

    with pytest.raises(ValidationError, match="both required and forbidden"):
        BenchmarkExpectedEvidence(
            required_artifact_paths=("src/customer.ts",),
            forbidden_artifact_paths=("src/customer.ts",),
        )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    (
        ("required_artifact_paths", ("../secret.ts",), "repository-relative"),
        ("required_pattern_ids", ("bad id",), "identifier characters"),
        ("required_knowledge_ids", ("RULE-1", "RULE-1"), "duplicates"),
    ),
)
def test_expected_evidence_rejects_ambiguous_values(
    field: str,
    value: tuple[str, ...],
    message: str,
) -> None:
    values: dict[str, tuple[str, ...]] = {
        "required_artifact_paths": ("src/customer.ts",),
        field: value,
    }
    with pytest.raises(ValidationError, match=message):
        BenchmarkExpectedEvidence.model_validate(values)


def test_task_rejects_unknown_format_unpinned_repository_and_extra_fields() -> None:
    values = _task().model_dump(mode="python")

    with pytest.raises(ValidationError, match="supported format identity"):
        BenchmarkTask.model_validate(
            {**values, "format_identity": {"name": "canonical_benchmark_task", "version": 2}}
        )
    with pytest.raises(ValidationError, match="no whitespace"):
        BenchmarkTask.model_validate({**values, "repository_version": "abc 123"})
    with pytest.raises(ValidationError):
        BenchmarkTask.model_validate({**values, "unknown": "rejected"})
