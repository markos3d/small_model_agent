import json
from pathlib import Path

from smc.application.aggregate_benchmark_retrieval_scores import (
    DeterministicBenchmarkRetrievalMicroAggregator,
)
from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_observation_set import BenchmarkRetrievalObservationSet
from smc.domain.benchmark_retrieval_aggregation import (
    CANONICAL_BENCHMARK_RETRIEVAL_MICRO_AGGREGATION_V1,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
OBSERVATION_SET_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-observation-set-v1.json"
AGGREGATION_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-retrieval-micro-aggregation-v1.json"


def test_versioned_exact_benchmark_retrieval_micro_aggregation_contract() -> None:
    observation_fixture = json.loads(OBSERVATION_SET_EXPECTED.read_text(encoding="utf-8"))
    expected = json.loads(AGGREGATION_EXPECTED.read_text(encoding="utf-8"))
    observation_set = BenchmarkRetrievalObservationSet.model_validate(
        observation_fixture["observation_set"]
    )
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)

    result = DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)

    assert expected["aggregation_contract"] == (
        CANONICAL_BENCHMARK_RETRIEVAL_MICRO_AGGREGATION_V1.model_dump(mode="json")
    )
    assert result.source_score_set is score_set
    assert result.source_score_set.source_observation_set is observation_set
    metric_names = tuple(expected["metrics"])
    for original, preserved in zip(
        score_set.task_scores,
        result.source_score_set.task_scores,
        strict=True,
    ):
        assert preserved is original
        assert preserved.score is original.score
        for metric_name in metric_names:
            assert getattr(preserved.score, metric_name) is getattr(original.score, metric_name)
    empty_pattern_evidence = score_set.task_scores[1].score.approved_pattern_inclusion
    assert (empty_pattern_evidence.numerator_count, empty_pattern_evidence.denominator_count) == (
        0,
        0,
    )
    actual_metrics = {
        metric_name: getattr(result, metric_name).model_dump(mode="json")
        for metric_name in metric_names
    }
    assert actual_metrics == expected["metrics"]
