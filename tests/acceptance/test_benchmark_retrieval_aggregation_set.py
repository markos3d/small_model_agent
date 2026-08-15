import json
from pathlib import Path

from smc.application.aggregate_benchmark_retrieval_scores import (
    DeterministicBenchmarkRetrievalMicroAggregator,
)
from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_observation_set import BenchmarkRetrievalObservationSet
from smc.domain.benchmark_retrieval_aggregation_set import (
    CANONICAL_BENCHMARK_BASELINE_ORDER,
    CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
    BenchmarkBaselineIdentity,
    BenchmarkBaselineRetrievalAggregation,
    BenchmarkRetrievalAggregationSet,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
OBSERVATION_SET_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-observation-set-v1.json"
AGGREGATION_SET_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-retrieval-aggregation-set-v1.json"


def test_versioned_baseline_keyed_retrieval_aggregation_set_contract() -> None:
    observation_fixture = json.loads(OBSERVATION_SET_EXPECTED.read_text(encoding="utf-8"))
    expected = json.loads(AGGREGATION_SET_EXPECTED.read_text(encoding="utf-8"))
    observation_set = BenchmarkRetrievalObservationSet.model_validate(
        observation_fixture["observation_set"]
    )
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)
    agents_aggregation = DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)
    smc_aggregation = DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)
    supplied = (
        BenchmarkBaselineRetrievalAggregation(
            baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
            aggregation=smc_aggregation,
        ),
        BenchmarkBaselineRetrievalAggregation(
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            aggregation=agents_aggregation,
        ),
    )

    result = BenchmarkRetrievalAggregationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        baseline_aggregations=supplied,
    )

    assert expected["aggregation_set_contract"] == (
        CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1.model_dump(mode="json")
    )
    assert expected["canonical_baseline_order"] == list(CANONICAL_BENCHMARK_BASELINE_ORDER)
    assert [item.baseline_identity for item in result.baseline_aggregations] == [
        BenchmarkBaselineIdentity(value) for value in expected["supplied_subset"]
    ]
    assert result.baseline_aggregations[0] is supplied[1]
    assert result.baseline_aggregations[0].aggregation is agents_aggregation
    assert result.baseline_aggregations[1] is supplied[0]
    assert result.baseline_aggregations[1].aggregation is smc_aggregation
    assert all(
        item.aggregation.source_score_set.source_observation_set.source_suite
        is observation_set.source_suite
        for item in result.baseline_aggregations
    )
