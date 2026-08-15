import json
from pathlib import Path

from smc.application.aggregate_benchmark_retrieval_scores import (
    DeterministicBenchmarkRetrievalMicroAggregator,
)
from smc.application.compare_benchmark_retrieval_aggregations import (
    DeterministicBenchmarkRetrievalComparator,
)
from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_observation_set import BenchmarkRetrievalObservationSet
from smc.domain.benchmark_retrieval_aggregation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
    BenchmarkBaselineIdentity,
    BenchmarkBaselineRetrievalAggregation,
    BenchmarkRetrievalAggregationSet,
)
from smc.domain.benchmark_retrieval_comparison import (
    CANONICAL_BENCHMARK_RETRIEVAL_COMPARISON_SET_V1,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
OBSERVATION_SET_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-observation-set-v1.json"
COMPARISON_SET_EXPECTED = (
    EXPECTED_ROOT / "phase5-benchmark-retrieval-comparison-set-v1.json"
)


def test_versioned_exact_baseline_retrieval_comparison_contract() -> None:
    observation_fixture = json.loads(OBSERVATION_SET_EXPECTED.read_text(encoding="utf-8"))
    expected = json.loads(COMPARISON_SET_EXPECTED.read_text(encoding="utf-8"))
    observation_set = BenchmarkRetrievalObservationSet.model_validate(
        observation_fixture["observation_set"]
    )
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)
    aggregation = DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)
    aggregation_set = BenchmarkRetrievalAggregationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        baseline_aggregations=(
            BenchmarkBaselineRetrievalAggregation(
                baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
                aggregation=aggregation,
            ),
            BenchmarkBaselineRetrievalAggregation(
                baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
                aggregation=aggregation,
            ),
        ),
    )

    result = DeterministicBenchmarkRetrievalComparator().compare(aggregation_set)
    comparison = result.comparisons[0]

    assert expected["comparison_set_contract"] == (
        CANONICAL_BENCHMARK_RETRIEVAL_COMPARISON_SET_V1.model_dump(mode="json")
    )
    assert expected["canonical_pair"] == [
        comparison.first_baseline_identity,
        comparison.second_baseline_identity,
    ]
    assert expected["metric_directions"] == {
        metric_name: getattr(comparison, metric_name).direction
        for metric_name in expected["metric_directions"]
    }
    assert all(
        getattr(comparison, metric_name).outcome == expected["equal_outcome"]
        for metric_name in expected["metric_directions"]
    )
    assert result.source_aggregation_set is aggregation_set
    assert comparison.selected_file_precision.first is aggregation.selected_file_precision
    assert comparison.selected_file_precision.second is aggregation.selected_file_precision
