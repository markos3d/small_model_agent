import pytest
from pydantic import ValidationError

from smc.application.score_benchmark_retrieval import (
    DeterministicBenchmarkRetrievalScorer,
)
from smc.domain.benchmark_retrieval import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
    BenchmarkRatioEvidence,
    BenchmarkRetrievalObservation,
)
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _task(*, optional_evidence: bool = True) -> BenchmarkTask:
    return BenchmarkTask(
        format_identity=CANONICAL_BENCHMARK_TASK_V1,
        task_id="customer-filtering",
        category=BenchmarkTaskCategory.CROSS_STACK_FEATURE,
        prompt="Add server-side filtering to the customer table.",
        repository_version="abc123",
        expected_evidence=BenchmarkExpectedEvidence(
            required_artifact_paths=("src/api.ts", "src/component.ts", "src/service.ts"),
            forbidden_artifact_paths=("src/mock.ts", "src/stories.ts"),
            required_knowledge_ids=("RULE-1",) if optional_evidence else (),
            required_pattern_ids=("angular-table", "spring-endpoint") if optional_evidence else (),
        ),
    )


def _observation() -> BenchmarkRetrievalObservation:
    return BenchmarkRetrievalObservation(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
        artifact_paths=("src/unexpected.ts", "src/service.ts", "src/mock.ts", "src/api.ts"),
        knowledge_ids=("RULE-EXTRA", "RULE-1"),
        approved_pattern_ids=("spring-endpoint",),
    )


def test_scores_exact_identity_evidence_for_all_five_retrieval_metrics() -> None:
    task = _task()
    observation = _observation()

    result = DeterministicBenchmarkRetrievalScorer().score(task, observation)

    assert result.source_task is task
    assert result.source_observation is observation
    assert result.selected_file_precision.model_dump(mode="python") == {
        "numerator_count": 2,
        "denominator_count": 4,
        "numerator_identities": ("src/api.ts", "src/service.ts"),
        "denominator_identities": (
            "src/api.ts",
            "src/mock.ts",
            "src/service.ts",
            "src/unexpected.ts",
        ),
    }
    assert result.required_artifact_recall.model_dump(mode="python") == {
        "numerator_count": 2,
        "denominator_count": 3,
        "numerator_identities": ("src/api.ts", "src/service.ts"),
        "denominator_identities": ("src/api.ts", "src/component.ts", "src/service.ts"),
    }
    assert result.forbidden_artifact_inclusion.model_dump(mode="python") == {
        "numerator_count": 1,
        "denominator_count": 4,
        "numerator_identities": ("src/mock.ts",),
        "denominator_identities": (
            "src/api.ts",
            "src/mock.ts",
            "src/service.ts",
            "src/unexpected.ts",
        ),
    }
    assert result.required_knowledge_inclusion.model_dump(mode="python") == {
        "numerator_count": 1,
        "denominator_count": 1,
        "numerator_identities": ("RULE-1",),
        "denominator_identities": ("RULE-1",),
    }
    assert result.approved_pattern_inclusion.model_dump(mode="python") == {
        "numerator_count": 1,
        "denominator_count": 2,
        "numerator_identities": ("spring-endpoint",),
        "denominator_identities": ("angular-table", "spring-endpoint"),
    }


def test_observation_is_immutable_normalized_and_requires_explicit_valid_inputs() -> None:
    observation = _observation()

    assert observation.artifact_paths == (
        "src/api.ts",
        "src/mock.ts",
        "src/service.ts",
        "src/unexpected.ts",
    )
    assert observation.knowledge_ids == ("RULE-1", "RULE-EXTRA")
    with pytest.raises(ValidationError):
        observation.artifact_paths = ()
    with pytest.raises(ValidationError, match="duplicates"):
        BenchmarkRetrievalObservation(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
            artifact_paths=("src/api.ts", "src/api.ts"),
            knowledge_ids=(),
            approved_pattern_ids=(),
        )
    with pytest.raises(ValidationError, match="repository-relative"):
        BenchmarkRetrievalObservation(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
            artifact_paths=("../api.ts",),
            knowledge_ids=(),
            approved_pattern_ids=(),
        )


def test_empty_observation_and_optional_ground_truth_preserve_exact_zero_denominators() -> None:
    observation = BenchmarkRetrievalObservation(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
        artifact_paths=(),
        knowledge_ids=(),
        approved_pattern_ids=(),
    )

    result = DeterministicBenchmarkRetrievalScorer().score(
        _task(optional_evidence=False), observation
    )

    assert result.selected_file_precision.numerator_count == 0
    assert result.selected_file_precision.denominator_count == 0
    assert result.required_artifact_recall.denominator_count == 3
    assert result.forbidden_artifact_inclusion.denominator_count == 0
    assert result.required_knowledge_inclusion.denominator_count == 0
    assert result.approved_pattern_inclusion.denominator_count == 0


def test_ratio_evidence_rejects_inexact_counts_ordering_and_membership() -> None:
    with pytest.raises(ValidationError, match="numerator count"):
        BenchmarkRatioEvidence(
            numerator_count=2,
            denominator_count=1,
            numerator_identities=("src/api.ts",),
            denominator_identities=("src/api.ts",),
        )
    with pytest.raises(ValidationError, match="deterministic ordering"):
        BenchmarkRatioEvidence(
            numerator_count=1,
            denominator_count=2,
            numerator_identities=("src/api.ts",),
            denominator_identities=("src/service.ts", "src/api.ts"),
        )
    with pytest.raises(ValidationError, match="must be in"):
        BenchmarkRatioEvidence(
            numerator_count=1,
            denominator_count=1,
            numerator_identities=("src/api.ts",),
            denominator_identities=("src/service.ts",),
        )
