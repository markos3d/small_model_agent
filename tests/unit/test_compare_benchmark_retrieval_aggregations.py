import pytest
from pydantic import ValidationError

from smc.application.aggregate_benchmark_retrieval_scores import (
    DeterministicBenchmarkRetrievalMicroAggregator,
)
from smc.application.compare_benchmark_retrieval_aggregations import (
    DeterministicBenchmarkRetrievalComparator,
)
from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_observation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
    BenchmarkRetrievalObservationSet,
    BenchmarkTaskRetrievalObservation,
)
from smc.domain.benchmark_retrieval import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
    BenchmarkRetrievalObservation,
)
from smc.domain.benchmark_retrieval_aggregation import (
    BenchmarkMicroRatioEvidence,
    BenchmarkRetrievalMicroAggregation,
)
from smc.domain.benchmark_retrieval_aggregation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
    BenchmarkBaselineIdentity,
    BenchmarkBaselineRetrievalAggregation,
    BenchmarkRetrievalAggregationSet,
)
from smc.domain.benchmark_retrieval_comparison import (
    BenchmarkMetricComparisonOutcome,
    BenchmarkMetricDirection,
    BenchmarkRetrievalComparisonSet,
)
from tests.unit.test_benchmark_retrieval_aggregation_set import _aggregation
from tests.unit.test_score_benchmark_retrieval_suite import _observation_set


def _ratio(numerator: int, denominator: int) -> BenchmarkMicroRatioEvidence:
    return BenchmarkMicroRatioEvidence(
        numerator_count=numerator,
        denominator_count=denominator,
    )


def _aggregation_set(
    identities: tuple[BenchmarkBaselineIdentity, ...],
) -> BenchmarkRetrievalAggregationSet:
    aggregations = []
    for identity in identities:
        aggregation = _aggregation()
        aggregations.append(
            BenchmarkBaselineRetrievalAggregation(
                baseline_identity=identity,
                aggregation=aggregation,
            )
        )
    return BenchmarkRetrievalAggregationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        baseline_aggregations=tuple(aggregations),
    )


def _aggregation_for(
    observation_set: BenchmarkRetrievalObservationSet,
) -> BenchmarkRetrievalMicroAggregation:
    score_set = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)
    return DeterministicBenchmarkRetrievalMicroAggregator().aggregate(score_set)


def _replacement_observation_set(
    source: BenchmarkRetrievalObservationSet,
    *,
    empty: bool,
) -> BenchmarkRetrievalObservationSet:
    bindings = tuple(
        BenchmarkTaskRetrievalObservation(
            task_id=task.task_id,
            observation=BenchmarkRetrievalObservation(
                format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
                artifact_paths=() if empty else task.expected_evidence.required_artifact_paths,
                knowledge_ids=() if empty else task.expected_evidence.required_knowledge_ids,
                approved_pattern_ids=() if empty else task.expected_evidence.required_pattern_ids,
            ),
        )
        for task in source.source_suite.tasks
    )
    return BenchmarkRetrievalObservationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
        source_suite=source.source_suite,
        task_observations=bindings,
    )


def test_comparator_emits_every_unique_pair_in_canonical_baseline_order() -> None:
    source = _aggregation_set(
        (
            BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            BenchmarkBaselineIdentity.AGENTS_MD,
        )
    )

    result = DeterministicBenchmarkRetrievalComparator().compare(source)

    assert result.source_aggregation_set is source
    assert tuple(
        (item.first_baseline_identity, item.second_baseline_identity)
        for item in result.comparisons
    ) == (
        (BenchmarkBaselineIdentity.USER_PROMPT_ONLY, BenchmarkBaselineIdentity.AGENTS_MD),
        (
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        ),
        (
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        ),
        (
            BenchmarkBaselineIdentity.AGENTS_MD,
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        ),
        (BenchmarkBaselineIdentity.AGENTS_MD, BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET),
        (
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
            BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        ),
    )
    first_pair = result.comparisons[0]
    assert first_pair.selected_file_precision.first is (
        source.baseline_aggregations[0].aggregation.selected_file_precision
    )
    assert first_pair.selected_file_precision.second is (
        source.baseline_aggregations[1].aggregation.selected_file_precision
    )

    subset_without_agents_or_smc = _aggregation_set(
        (
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        )
    )
    subset_result = DeterministicBenchmarkRetrievalComparator().compare(
        subset_without_agents_or_smc
    )
    assert tuple(
        (item.first_baseline_identity, item.second_baseline_identity)
        for item in subset_result.comparisons
    ) == (
        (
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        ),
    )


def test_comparator_uses_exact_direction_and_zero_denominator_rules() -> None:
    observed = _observation_set()
    empty = _replacement_observation_set(observed, empty=True)
    perfect = _replacement_observation_set(observed, empty=False)
    source = BenchmarkRetrievalAggregationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1,
        baseline_aggregations=(
            BenchmarkBaselineRetrievalAggregation(
                baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
                aggregation=_aggregation_for(observed),
            ),
            BenchmarkBaselineRetrievalAggregation(
                baseline_identity=BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
                aggregation=_aggregation_for(perfect),
            ),
            BenchmarkBaselineRetrievalAggregation(
                baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
                aggregation=_aggregation_for(empty),
            ),
        ),
    )

    comparisons = DeterministicBenchmarkRetrievalComparator().compare(source).comparisons
    comparison = comparisons[0]

    assert comparison.selected_file_precision.outcome == (
        BenchmarkMetricComparisonOutcome.SECOND_BETTER
    )
    assert comparison.required_artifact_recall.outcome == (
        BenchmarkMetricComparisonOutcome.SECOND_BETTER
    )
    assert comparison.forbidden_artifact_inclusion.direction == (
        BenchmarkMetricDirection.LOWER_IS_BETTER
    )
    assert comparison.forbidden_artifact_inclusion.outcome == (
        BenchmarkMetricComparisonOutcome.SECOND_BETTER
    )
    assert comparison.required_knowledge_inclusion.outcome == (
        BenchmarkMetricComparisonOutcome.EQUAL
    )
    assert comparison.approved_pattern_inclusion.outcome == (
        BenchmarkMetricComparisonOutcome.SECOND_BETTER
    )
    assert comparisons[1].selected_file_precision.outcome == (
        BenchmarkMetricComparisonOutcome.NOT_COMPARABLE
    )


def test_single_baseline_emits_no_pairs_and_complete_source_remains_immutable() -> None:
    source = _aggregation_set((BenchmarkBaselineIdentity.USER_PROMPT_ONLY,))

    result = DeterministicBenchmarkRetrievalComparator().compare(source)

    assert result.comparisons == ()
    assert result.source_aggregation_set is source
    assert result.source_aggregation_set.baseline_aggregations[0] is (
        source.baseline_aggregations[0]
    )
    with pytest.raises(ValidationError):
        result.comparisons = ()


def test_contract_rejects_incomplete_pairs_wrong_evidence_and_extra_fields() -> None:
    source = _aggregation_set(
        (
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            BenchmarkBaselineIdentity.AGENTS_MD,
            BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        )
    )
    result = DeterministicBenchmarkRetrievalComparator().compare(source)
    values = result.model_dump(mode="python")
    values["source_aggregation_set"] = source

    with pytest.raises(ValidationError, match="every unique baseline pair"):
        BenchmarkRetrievalComparisonSet.model_validate(
            {**values, "comparisons": values["comparisons"][:-1]}
        )

    first_comparison = result.comparisons[0]
    wrong_metric = first_comparison.selected_file_precision.model_copy(
        update={"first": _ratio(0, 1)}
    )
    wrong_comparison = first_comparison.model_copy(
        update={"selected_file_precision": wrong_metric}
    )
    with pytest.raises(ValidationError, match="preserve exact counts"):
        BenchmarkRetrievalComparisonSet(
            format_identity=result.format_identity,
            source_aggregation_set=source,
            comparisons=(wrong_comparison, *result.comparisons[1:]),
        )

    with pytest.raises(ValidationError):
        BenchmarkRetrievalComparisonSet.model_validate({**values, "percentage": 0.5})
