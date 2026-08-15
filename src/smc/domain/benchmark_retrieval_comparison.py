"""Closed Phase 5 contract for exact baseline-pair retrieval comparisons."""

from __future__ import annotations

from enum import StrEnum
from itertools import combinations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.benchmark_retrieval_aggregation import BenchmarkMicroRatioEvidence
from smc.domain.benchmark_retrieval_aggregation_set import (
    BenchmarkBaselineIdentity,
    BenchmarkRetrievalAggregationSet,
)


class BenchmarkRetrievalComparisonSetFormatIdentity(BaseModel):
    """Stable name and version of one baseline-comparison evidence contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_RETRIEVAL_COMPARISON_SET_V1 = (
    BenchmarkRetrievalComparisonSetFormatIdentity(
        name="canonical_benchmark_retrieval_comparison_set",
        version=1,
    )
)


class BenchmarkMetricDirection(StrEnum):
    """Whether a greater or smaller exact ratio is the better metric result."""

    HIGHER_IS_BETTER = "higher_is_better"
    LOWER_IS_BETTER = "lower_is_better"


class BenchmarkMetricComparisonOutcome(StrEnum):
    """Exact ordered-pair outcome, with zero denominators left incomparable."""

    FIRST_BETTER = "first_better"
    EQUAL = "equal"
    SECOND_BETTER = "second_better"
    NOT_COMPARABLE = "not_comparable"


class BenchmarkMetricComparisonEvidence(BaseModel):
    """Both unchanged exact ratio records plus their direction and outcome."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    direction: BenchmarkMetricDirection
    first: BenchmarkMicroRatioEvidence
    second: BenchmarkMicroRatioEvidence
    outcome: BenchmarkMetricComparisonOutcome

    @model_validator(mode="after")
    def validate_outcome(self) -> BenchmarkMetricComparisonEvidence:
        expected = _comparison_outcome(self.first, self.second, self.direction)
        if self.outcome != expected:
            raise ValueError("benchmark metric comparison outcome must match its exact evidence")
        return self


class BenchmarkRetrievalBaselineComparison(BaseModel):
    """One canonically ordered unordered baseline pair and its five metric comparisons."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    first_baseline_identity: BenchmarkBaselineIdentity
    second_baseline_identity: BenchmarkBaselineIdentity
    selected_file_precision: BenchmarkMetricComparisonEvidence
    required_artifact_recall: BenchmarkMetricComparisonEvidence
    forbidden_artifact_inclusion: BenchmarkMetricComparisonEvidence
    required_knowledge_inclusion: BenchmarkMetricComparisonEvidence
    approved_pattern_inclusion: BenchmarkMetricComparisonEvidence


class BenchmarkRetrievalComparisonSet(BaseModel):
    """Every unique unordered pair from one unchanged aggregation set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkRetrievalComparisonSetFormatIdentity
    source_aggregation_set: BenchmarkRetrievalAggregationSet
    comparisons: tuple[BenchmarkRetrievalBaselineComparison, ...]

    @model_validator(mode="after")
    def validate_contract(self) -> BenchmarkRetrievalComparisonSet:
        if self.format_identity != CANONICAL_BENCHMARK_RETRIEVAL_COMPARISON_SET_V1:
            raise ValueError("benchmark retrieval comparison set requires the supported identity")

        bindings = self.source_aggregation_set.baseline_aggregations
        expected_pairs = tuple(
            (first.baseline_identity, second.baseline_identity)
            for first, second in combinations(bindings, 2)
        )
        actual_pairs = tuple(
            (item.first_baseline_identity, item.second_baseline_identity)
            for item in self.comparisons
        )
        if actual_pairs != expected_pairs:
            raise ValueError(
                "benchmark retrieval comparisons must cover every unique baseline pair "
                "in canonical order"
            )

        bindings_by_identity = {item.baseline_identity: item for item in bindings}
        directions = {
            "selected_file_precision": BenchmarkMetricDirection.HIGHER_IS_BETTER,
            "required_artifact_recall": BenchmarkMetricDirection.HIGHER_IS_BETTER,
            "forbidden_artifact_inclusion": BenchmarkMetricDirection.LOWER_IS_BETTER,
            "required_knowledge_inclusion": BenchmarkMetricDirection.HIGHER_IS_BETTER,
            "approved_pattern_inclusion": BenchmarkMetricDirection.HIGHER_IS_BETTER,
        }
        for comparison in self.comparisons:
            first = bindings_by_identity[comparison.first_baseline_identity].aggregation
            second = bindings_by_identity[comparison.second_baseline_identity].aggregation
            for metric_name, direction in directions.items():
                evidence = getattr(comparison, metric_name)
                if evidence.direction != direction:
                    raise ValueError(
                        f"benchmark retrieval {metric_name} comparison has the wrong direction"
                    )
                if evidence.first != getattr(first, metric_name) or evidence.second != getattr(
                    second, metric_name
                ):
                    raise ValueError(
                        f"benchmark retrieval {metric_name} comparison must preserve exact counts"
                    )
        return self


def _comparison_outcome(
    first: BenchmarkMicroRatioEvidence,
    second: BenchmarkMicroRatioEvidence,
    direction: BenchmarkMetricDirection,
) -> BenchmarkMetricComparisonOutcome:
    if first.denominator_count == 0 or second.denominator_count == 0:
        return BenchmarkMetricComparisonOutcome.NOT_COMPARABLE

    first_cross_product = first.numerator_count * second.denominator_count
    second_cross_product = second.numerator_count * first.denominator_count
    if first_cross_product == second_cross_product:
        return BenchmarkMetricComparisonOutcome.EQUAL

    first_ratio_is_greater = first_cross_product > second_cross_product
    first_is_better = first_ratio_is_greater == (
        direction == BenchmarkMetricDirection.HIGHER_IS_BETTER
    )
    return (
        BenchmarkMetricComparisonOutcome.FIRST_BETTER
        if first_is_better
        else BenchmarkMetricComparisonOutcome.SECOND_BETTER
    )
