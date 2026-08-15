"""Closed Phase 5 contract for baseline-keyed retrieval micro aggregations."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.benchmark_retrieval_aggregation import BenchmarkRetrievalMicroAggregation


class BenchmarkRetrievalAggregationSetFormatIdentity(BaseModel):
    """Stable name and version of one baseline-keyed aggregation-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1 = BenchmarkRetrievalAggregationSetFormatIdentity(
    name="canonical_benchmark_retrieval_aggregation_set",
    version=1,
)


class BenchmarkBaselineIdentity(StrEnum):
    """Closed identities for the four documented Phase 5 baselines."""

    USER_PROMPT_ONLY = "user_prompt_only"
    AGENTS_MD = "agents_md"
    MANUALLY_SELECTED_FILES = "manually_selected_files"
    SMC_CONTEXT_PACKET = "smc_context_packet"


CANONICAL_BENCHMARK_BASELINE_ORDER = tuple(BenchmarkBaselineIdentity)
_BENCHMARK_BASELINE_ORDER = {
    baseline: order for order, baseline in enumerate(CANONICAL_BENCHMARK_BASELINE_ORDER)
}


class BenchmarkBaselineRetrievalAggregation(BaseModel):
    """One baseline identity and its unchanged completed micro aggregation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    baseline_identity: BenchmarkBaselineIdentity
    aggregation: BenchmarkRetrievalMicroAggregation


class BenchmarkRetrievalAggregationSet(BaseModel):
    """A canonical non-empty supplied baseline subset for one benchmark suite."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkRetrievalAggregationSetFormatIdentity
    baseline_aggregations: tuple[BenchmarkBaselineRetrievalAggregation, ...] = Field(min_length=1)

    @field_validator("baseline_aggregations")
    @classmethod
    def order_unique_baseline_aggregations(
        cls,
        baseline_aggregations: tuple[BenchmarkBaselineRetrievalAggregation, ...],
    ) -> tuple[BenchmarkBaselineRetrievalAggregation, ...]:
        baseline_identities = tuple(item.baseline_identity for item in baseline_aggregations)
        if len(set(baseline_identities)) != len(baseline_identities):
            raise ValueError("benchmark retrieval aggregation baseline identities must be unique")
        return tuple(
            sorted(
                baseline_aggregations,
                key=lambda item: _BENCHMARK_BASELINE_ORDER[item.baseline_identity],
            )
        )

    @model_validator(mode="after")
    def validate_contract(self) -> BenchmarkRetrievalAggregationSet:
        if self.format_identity != CANONICAL_BENCHMARK_RETRIEVAL_AGGREGATION_SET_V1:
            raise ValueError(
                "benchmark retrieval aggregation set requires the supported format identity"
            )

        source_suites = tuple(
            item.aggregation.source_score_set.source_observation_set.source_suite
            for item in self.baseline_aggregations
        )
        if any(source_suite != source_suites[0] for source_suite in source_suites[1:]):
            raise ValueError(
                "benchmark retrieval aggregations must preserve the same benchmark suite"
            )
        return self
