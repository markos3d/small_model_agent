"""Content-free benchmark measurements, separate from human judgments."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.context_json_accounting import ContextJsonTokenEstimatorIdentity
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    ModelCheckpointIdentity,
)
from smc.domain.user_prompt_only_runtime_observation import (
    ElapsedTimeEvidence,
    OpenAiCompatibleRuntimeEvidence,
    TerminationEvidence,
    TokenCountEvidence,
)


class MetricRatio(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    numerator_count: int = Field(ge=0, strict=True)
    denominator_count: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_counts(self) -> MetricRatio:
        if self.numerator_count > self.denominator_count:
            raise ValueError("metric numerator must not exceed its denominator")
        return self


class RetrievalMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    selected_file_precision: MetricRatio
    required_artifact_recall: MetricRatio
    forbidden_artifact_inclusion: MetricRatio
    required_knowledge_inclusion: MetricRatio
    approved_pattern_inclusion: MetricRatio


class BenchmarkTaskMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str
    invocation_outcome: Literal["succeeded", "failed"]
    runtime: OpenAiCompatibleRuntimeEvidence
    elapsed_time: ElapsedTimeEvidence
    api_token_counts: TokenCountEvidence
    termination: TerminationEvidence
    additional_context_utf8_bytes: int = Field(ge=0, strict=True)
    context_estimated_tokens: int | None = Field(default=None, ge=0, strict=True)
    context_estimator_identity: ContextJsonTokenEstimatorIdentity | None = None
    retrieval: RetrievalMetrics | None = None
    retrieval_unavailable_reason: Literal["unstructured_instruction_input"] | None = None

    @model_validator(mode="after")
    def validate_availability(self) -> BenchmarkTaskMetrics:
        if (self.retrieval is None) != (self.retrieval_unavailable_reason is not None):
            raise ValueError("missing retrieval requires an explicit unavailable reason")
        return self


class ObservedTotal(BaseModel):
    """Sum of available measurements with explicit coverage; absent is never zero."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    total: int | None = Field(ge=0, strict=True)
    observed_task_count: int = Field(ge=0, strict=True)
    unavailable_task_count: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_availability(self) -> ObservedTotal:
        if (self.total is None) != (self.observed_task_count == 0):
            raise ValueError("a total exists exactly when measurements are available")
        return self


class BenchmarkMetricsSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_count: int = Field(gt=0, strict=True)
    succeeded_task_count: int = Field(ge=0, strict=True)
    failed_task_count: int = Field(ge=0, strict=True)
    elapsed_time_ms: ObservedTotal
    prompt_tokens: ObservedTotal
    generated_tokens: ObservedTotal
    total_tokens: ObservedTotal
    context_estimated_tokens: ObservedTotal
    additional_context_utf8_bytes: int = Field(ge=0, strict=True)
    retrieval: RetrievalMetrics | None
    retrieval_observed_task_count: int = Field(ge=0, strict=True)
    retrieval_unavailable_task_count: int = Field(ge=0, strict=True)


class BenchmarkMetricsReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: Literal["canonical_benchmark_metrics_report"] = (
        "canonical_benchmark_metrics_report"
    )
    version: Literal[1] = 1
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str
    suite_id: str
    suite_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_checkpoint: ModelCheckpointIdentity = QWEN38_27B_NVFP4_CHECKPOINT
    tasks: tuple[BenchmarkTaskMetrics, ...] = Field(min_length=1)
    summary: BenchmarkMetricsSummary

    @model_validator(mode="after")
    def validate_summary(self) -> BenchmarkMetricsReport:
        if self.model_checkpoint != QWEN38_27B_NVFP4_CHECKPOINT:
            raise ValueError("report requires the canonical checkpoint")
        if len({task.task_id for task in self.tasks}) != len(self.tasks):
            raise ValueError("report requires unique task IDs")
        if self.summary != summarize_task_metrics(self.tasks):
            raise ValueError("report summary must equal its complete task measurements")
        return self


class BenchmarkMetricsReportFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reason: Literal["invalid_run_id", "not_found", "storage_unavailable", "invalid_stored_evidence"]


def sum_observed(values: tuple[int | None, ...]) -> ObservedTotal:
    present = tuple(value for value in values if value is not None)
    return ObservedTotal(
        total=sum(present) if present else None,
        observed_task_count=len(present),
        unavailable_task_count=len(values) - len(present),
    )


def summarize_task_metrics(tasks: tuple[BenchmarkTaskMetrics, ...]) -> BenchmarkMetricsSummary:
    from smc.domain.user_prompt_only_runtime_observation import (
        AvailableElapsedTimeEvidence,
        AvailableTokenCountEvidence,
    )

    def token_total(name: str) -> ObservedTotal:
        return sum_observed(
            tuple(
                getattr(task.api_token_counts, name)
                if isinstance(task.api_token_counts, AvailableTokenCountEvidence)
                else None
                for task in tasks
            )
        )

    retrieval = tuple(task.retrieval for task in tasks if task.retrieval is not None)
    aggregated = None
    if retrieval:
        aggregated = RetrievalMetrics(
            **{
                name: MetricRatio(
                    numerator_count=sum(getattr(item, name).numerator_count for item in retrieval),
                    denominator_count=sum(
                        getattr(item, name).denominator_count for item in retrieval
                    ),
                )
                for name in RetrievalMetrics.model_fields
            }
        )
    succeeded = sum(task.invocation_outcome == "succeeded" for task in tasks)
    return BenchmarkMetricsSummary(
        task_count=len(tasks),
        succeeded_task_count=succeeded,
        failed_task_count=len(tasks) - succeeded,
        elapsed_time_ms=sum_observed(
            tuple(
                task.elapsed_time.elapsed_time_ms
                if isinstance(task.elapsed_time, AvailableElapsedTimeEvidence)
                else None
                for task in tasks
            )
        ),
        prompt_tokens=token_total("prompt_token_count"),
        generated_tokens=token_total("generated_token_count"),
        total_tokens=token_total("total_token_count"),
        context_estimated_tokens=sum_observed(
            tuple(task.context_estimated_tokens for task in tasks)
        ),
        additional_context_utf8_bytes=sum(task.additional_context_utf8_bytes for task in tasks),
        retrieval=aggregated,
        retrieval_observed_task_count=len(retrieval),
        retrieval_unavailable_task_count=len(tasks) - len(retrieval),
    )
