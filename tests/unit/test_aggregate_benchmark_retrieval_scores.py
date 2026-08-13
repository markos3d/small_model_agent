import pytest
from pydantic import ValidationError

from smc.application.aggregate_benchmark_retrieval_scores import (
    DeterministicBenchmarkRetrievalMicroAggregator,
)
from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_retrieval_aggregation import (
    BenchmarkRetrievalMicroAggregation,
)
from tests.unit.test_score_benchmark_retrieval_suite import _observation_set


def test_micro_aggregates_exact_counts_and_preserves_the_complete_score_set() -> None:
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(_observation_set())

    result = DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)

    assert result.source_score_set is score_set
    assert result.source_score_set.source_observation_set is score_set.source_observation_set
    for source_task_score, preserved_task_score in zip(
        score_set.task_scores,
        result.source_score_set.task_scores,
        strict=True,
    ):
        assert preserved_task_score is source_task_score
        assert preserved_task_score.score is source_task_score.score
        assert (
            preserved_task_score.score.selected_file_precision
            is source_task_score.score.selected_file_precision
        )
    assert result.selected_file_precision.model_dump(mode="python") == {
        "numerator_count": 2,
        "denominator_count": 4,
    }
    assert result.required_artifact_recall.model_dump(mode="python") == {
        "numerator_count": 2,
        "denominator_count": 4,
    }
    assert result.forbidden_artifact_inclusion.model_dump(mode="python") == {
        "numerator_count": 2,
        "denominator_count": 4,
    }
    assert result.required_knowledge_inclusion.model_dump(mode="python") == {
        "numerator_count": 2,
        "denominator_count": 2,
    }
    assert result.approved_pattern_inclusion.model_dump(mode="python") == {
        "numerator_count": 0,
        "denominator_count": 2,
    }
    with pytest.raises(ValidationError):
        result.selected_file_precision = result.required_artifact_recall


def test_micro_aggregation_rejects_identity_inconsistent_counts_and_extra_fields() -> None:
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(_observation_set())
    result = DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)
    values = result.model_dump(mode="python")
    values["source_score_set"] = score_set

    with pytest.raises(ValidationError, match="supported aggregation identity"):
        BenchmarkRetrievalMicroAggregation.model_validate(
            {
                **values,
                "aggregation_identity": {
                    "name": "canonical_benchmark_retrieval_micro_aggregation",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="selected_file_precision.*exact micro count sums"):
        BenchmarkRetrievalMicroAggregation.model_validate(
            {
                **values,
                "selected_file_precision": {
                    "numerator_count": 1,
                    "denominator_count": 4,
                },
            }
        )
    with pytest.raises(ValidationError):
        BenchmarkRetrievalMicroAggregation.model_validate({**values, "average": 0.5})
