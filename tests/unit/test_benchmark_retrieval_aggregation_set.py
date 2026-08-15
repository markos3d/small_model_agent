import pytest
from pydantic import ValidationError

from smc.application.aggregate_benchmark_retrieval_scores import (
    DeterministicBenchmarkRetrievalMicroAggregator,
)
from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_retrieval_aggregation import BenchmarkRetrievalMicroAggregation
from smc.domain.benchmark_retrieval_aggregation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
    BenchmarkBaselineIdentity,
    BenchmarkBaselineRetrievalAggregation,
    BenchmarkRetrievalAggregationSet,
)
from tests.unit.test_score_benchmark_retrieval_suite import _observation_set


def _aggregation() -> BenchmarkRetrievalMicroAggregation:
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(_observation_set())
    return DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)


def test_set_orders_explicit_subset_and_preserves_every_complete_aggregation() -> None:
    agents_aggregation = _aggregation()
    smc_aggregation = _aggregation()
    agents_binding = BenchmarkBaselineRetrievalAggregation(
        baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
        aggregation=agents_aggregation,
    )
    smc_binding = BenchmarkBaselineRetrievalAggregation(
        baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        aggregation=smc_aggregation,
    )

    result = BenchmarkRetrievalAggregationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        baseline_aggregations=(smc_binding, agents_binding),
    )

    assert result.baseline_aggregations == (agents_binding, smc_binding)
    assert result.baseline_aggregations[0] is agents_binding
    assert result.baseline_aggregations[0].aggregation is agents_aggregation
    assert result.baseline_aggregations[0].aggregation.source_score_set is (
        agents_aggregation.source_score_set
    )
    assert result.baseline_aggregations[1] is smc_binding
    assert result.baseline_aggregations[1].aggregation is smc_aggregation
    for binding, supplied in zip(
        result.baseline_aggregations,
        (agents_aggregation, smc_aggregation),
        strict=True,
    ):
        assert binding.aggregation.selected_file_precision is supplied.selected_file_precision
        assert binding.aggregation.required_artifact_recall is supplied.required_artifact_recall
        assert (
            binding.aggregation.forbidden_artifact_inclusion
            is supplied.forbidden_artifact_inclusion
        )
        assert (
            binding.aggregation.required_knowledge_inclusion
            is supplied.required_knowledge_inclusion
        )
        assert binding.aggregation.approved_pattern_inclusion is supplied.approved_pattern_inclusion
    with pytest.raises(ValidationError):
        result.baseline_aggregations = ()


def test_set_accepts_one_baseline_and_rejects_empty_or_duplicate_coverage() -> None:
    aggregation = _aggregation()
    binding = BenchmarkBaselineRetrievalAggregation(
        baseline_identity=BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        aggregation=aggregation,
    )

    result = BenchmarkRetrievalAggregationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        baseline_aggregations=(binding,),
    )

    assert result.baseline_aggregations == (binding,)
    with pytest.raises(ValidationError):
        BenchmarkRetrievalAggregationSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
            baseline_aggregations=(),
        )
    with pytest.raises(ValidationError, match="baseline identities must be unique"):
        BenchmarkRetrievalAggregationSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
            baseline_aggregations=(binding, binding.model_copy()),
        )


def test_set_rejects_suite_discontinuity_unknown_identity_and_extra_fields() -> None:
    first = _aggregation()
    second = _aggregation()
    different_suite = second.source_score_set.source_observation_set.source_suite.model_copy(
        update={"suite_id": "different-suite"}
    )
    different_observation_set = second.source_score_set.source_observation_set.model_copy(
        update={"source_suite": different_suite}
    )
    different_score_set = second.source_score_set.model_copy(
        update={"source_observation_set": different_observation_set}
    )
    second = second.model_copy(update={"source_score_set": different_score_set})
    bindings = (
        BenchmarkBaselineRetrievalAggregation(
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            aggregation=first,
        ),
        BenchmarkBaselineRetrievalAggregation(
            baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
            aggregation=second,
        ),
    )
    values = {
        "format_identity": CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        "baseline_aggregations": bindings[:1],
    }

    with pytest.raises(ValidationError, match="same benchmark suite"):
        BenchmarkRetrievalAggregationSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
            baseline_aggregations=bindings,
        )
    with pytest.raises(ValidationError, match="supported format identity"):
        BenchmarkRetrievalAggregationSet.model_validate(
            {
                **values,
                "format_identity": {
                    "name": "canonical_benchmark_retrieval_aggregation_set",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError):
        BenchmarkBaselineRetrievalAggregation.model_validate(
            {
                "baseline_identity": "unknown",
                "aggregation": first,
            }
        )
    with pytest.raises(ValidationError):
        BenchmarkRetrievalAggregationSet.model_validate({**values, "comparison": 0.5})
