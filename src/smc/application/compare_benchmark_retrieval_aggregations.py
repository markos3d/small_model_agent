"""Compare all explicitly supplied baseline aggregations using exact integer evidence."""

from __future__ import annotations

from itertools import combinations

from smc.domain.benchmark_retrieval_aggregation import BenchmarkMicroRatioEvidence
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkRetrievalAggregationSet
from smc.domain.benchmark_retrieval_comparison import (
    CANONICAL_BENCHMARK_RETRIEVAL_COMPARISON_SET_V1,
    BenchmarkMetricComparisonEvidence,
    BenchmarkMetricComparisonOutcome,
    BenchmarkMetricDirection,
    BenchmarkRetrievalBaselineComparison,
    BenchmarkRetrievalComparisonSet,
)


class DeterministicBenchmarkRetrievalComparator:
    """Emit one exact comparison for every canonical unordered baseline pair."""

    def compare(
        self,
        aggregation_set: BenchmarkRetrievalAggregationSet,
    ) -> BenchmarkRetrievalComparisonSet:
        def compare_metric(
            first: BenchmarkMicroRatioEvidence,
            second: BenchmarkMicroRatioEvidence,
            direction: BenchmarkMetricDirection,
        ) -> BenchmarkMetricComparisonEvidence:
            if first.denominator_count == 0 or second.denominator_count == 0:
                outcome = BenchmarkMetricComparisonOutcome.NOT_COMPARABLE
            else:
                first_product = first.numerator_count * second.denominator_count
                second_product = second.numerator_count * first.denominator_count
                if first_product == second_product:
                    outcome = BenchmarkMetricComparisonOutcome.EQUAL
                else:
                    first_is_better = (first_product > second_product) == (
                        direction == BenchmarkMetricDirection.HIGHER_IS_BETTER
                    )
                    outcome = (
                        BenchmarkMetricComparisonOutcome.FIRST_BETTER
                        if first_is_better
                        else BenchmarkMetricComparisonOutcome.SECOND_BETTER
                    )
            return BenchmarkMetricComparisonEvidence(
                direction=direction,
                first=first,
                second=second,
                outcome=outcome,
            )

        comparisons = []
        for first_binding, second_binding in combinations(
            aggregation_set.baseline_aggregations, 2
        ):
            first = first_binding.aggregation
            second = second_binding.aggregation
            comparisons.append(
                BenchmarkRetrievalBaselineComparison(
                    first_baseline_identity=first_binding.baseline_identity,
                    second_baseline_identity=second_binding.baseline_identity,
                    selected_file_precision=compare_metric(
                        first.selected_file_precision,
                        second.selected_file_precision,
                        BenchmarkMetricDirection.HIGHER_IS_BETTER,
                    ),
                    required_artifact_recall=compare_metric(
                        first.required_artifact_recall,
                        second.required_artifact_recall,
                        BenchmarkMetricDirection.HIGHER_IS_BETTER,
                    ),
                    forbidden_artifact_inclusion=compare_metric(
                        first.forbidden_artifact_inclusion,
                        second.forbidden_artifact_inclusion,
                        BenchmarkMetricDirection.LOWER_IS_BETTER,
                    ),
                    required_knowledge_inclusion=compare_metric(
                        first.required_knowledge_inclusion,
                        second.required_knowledge_inclusion,
                        BenchmarkMetricDirection.HIGHER_IS_BETTER,
                    ),
                    approved_pattern_inclusion=compare_metric(
                        first.approved_pattern_inclusion,
                        second.approved_pattern_inclusion,
                        BenchmarkMetricDirection.HIGHER_IS_BETTER,
                    ),
                )
            )

        return BenchmarkRetrievalComparisonSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_COMPARISON_SET_V1,
            source_aggregation_set=aggregation_set,
            comparisons=tuple(comparisons),
        )
