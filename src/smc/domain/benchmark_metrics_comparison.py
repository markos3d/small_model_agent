"""Exact measurement differences with explicit comparability and coverage."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from smc.domain.benchmark_metrics_report import BenchmarkMetricsReport, MetricRatio


class MeasurementDifference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    candidate_minus_reference: int | None
    unavailable_reason: (
        Literal["incomplete_measurements", "different_estimators", "runtime_not_comparable"] | None
    ) = None

    @model_validator(mode="after")
    def validate_availability(self) -> MeasurementDifference:
        if (self.candidate_minus_reference is None) != (self.unavailable_reason is not None):
            raise ValueError("unavailable differences require a reason")
        return self


class RetrievalRatioDifference(BaseModel):
    """Unreduced candidate/reference subtraction, never a grade or a winner."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    reference: MetricRatio | None
    candidate: MetricRatio | None
    numerator: int | None
    denominator: int | None
    unavailable_reason: Literal["unavailable_retrieval", "zero_denominator"] | None

    @model_validator(mode="after")
    def validate_difference(self) -> RetrievalRatioDifference:
        reference, candidate = self.reference, self.candidate
        expected: tuple[int | None, int | None, str | None]
        if reference is None or candidate is None:
            expected = (None, None, "unavailable_retrieval")
        elif reference.denominator_count == 0 or candidate.denominator_count == 0:
            expected = (None, None, "zero_denominator")
        else:
            expected = (
                candidate.numerator_count * reference.denominator_count
                - reference.numerator_count * candidate.denominator_count,
                candidate.denominator_count * reference.denominator_count,
                None,
            )
        if (self.numerator, self.denominator, self.unavailable_reason) != expected:
            raise ValueError("ratio difference must preserve exact source arithmetic")
        return self


class BenchmarkMetricsComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: Literal["canonical_benchmark_metrics_comparison"] = (
        "canonical_benchmark_metrics_comparison"
    )
    version: Literal[1] = 1
    reference: BenchmarkMetricsReport
    candidate: BenchmarkMetricsReport
    elapsed_time_ms: MeasurementDifference
    prompt_tokens: MeasurementDifference
    generated_tokens: MeasurementDifference
    total_tokens: MeasurementDifference
    context_estimated_tokens: MeasurementDifference
    additional_context_utf8_bytes: int
    selected_file_precision: RetrievalRatioDifference
    required_artifact_recall: RetrievalRatioDifference
    forbidden_artifact_inclusion: RetrievalRatioDifference
    required_knowledge_inclusion: RetrievalRatioDifference
    approved_pattern_inclusion: RetrievalRatioDifference


class BenchmarkMetricsComparisonFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reason: Literal["same_source", "different_suite", "different_checkpoint", "source_unavailable"]
    source_role: Literal["reference", "candidate"] | None = None
    source_reason: str | None = None
