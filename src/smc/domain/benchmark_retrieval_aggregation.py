"""Closed Phase 5 contract for exact micro aggregation of one retrieval score set."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.benchmark_score_set import BenchmarkRetrievalScoreSet


class BenchmarkRetrievalAggregationIdentity(BaseModel):
    """Stable name and version of one suite-level retrieval aggregation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_RETRIEVAL_MICRO_AGGREGATION_V1 = BenchmarkRetrievalAggregationIdentity(
    name="canonical_benchmark_retrieval_micro_aggregation",
    version=1,
)


class BenchmarkMicroRatioEvidence(BaseModel):
    """Exact sums of all task-level numerator and denominator counts for one metric."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    numerator_count: int = Field(ge=0, strict=True)
    denominator_count: int = Field(ge=0, strict=True)


class BenchmarkRetrievalMicroAggregation(BaseModel):
    """Five exact micro aggregates retaining the complete supplied retrieval score set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    aggregation_identity: BenchmarkRetrievalAggregationIdentity
    source_score_set: BenchmarkRetrievalScoreSet
    selected_file_precision: BenchmarkMicroRatioEvidence
    required_artifact_recall: BenchmarkMicroRatioEvidence
    forbidden_artifact_inclusion: BenchmarkMicroRatioEvidence
    required_knowledge_inclusion: BenchmarkMicroRatioEvidence
    approved_pattern_inclusion: BenchmarkMicroRatioEvidence

    @model_validator(mode="after")
    def validate_aggregation(self) -> BenchmarkRetrievalMicroAggregation:
        if self.aggregation_identity != CANONICAL_BENCHMARK_RETRIEVAL_MICRO_AGGREGATION_V1:
            raise ValueError(
                "benchmark retrieval aggregation requires the supported aggregation identity"
            )

        metric_names = (
            "selected_file_precision",
            "required_artifact_recall",
            "forbidden_artifact_inclusion",
            "required_knowledge_inclusion",
            "approved_pattern_inclusion",
        )
        for metric_name in metric_names:
            task_evidence = tuple(
                getattr(task_score.score, metric_name)
                for task_score in self.source_score_set.task_scores
            )
            expected = BenchmarkMicroRatioEvidence(
                numerator_count=sum(item.numerator_count for item in task_evidence),
                denominator_count=sum(item.denominator_count for item in task_evidence),
            )
            if getattr(self, metric_name) != expected:
                raise ValueError(
                    f"benchmark retrieval {metric_name} must equal its exact micro count sums"
                )
        return self
