"""Closed Phase 5 contract for preparing one loaded task for one baseline."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task import BenchmarkTask


class BenchmarkTaskPreparationFormatIdentity(BaseModel):
    """Stable name and version of one benchmark-task preparation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_TASK_PREPARATION_V1 = BenchmarkTaskPreparationFormatIdentity(
    name="canonical_benchmark_task_preparation",
    version=1,
)


class BenchmarkTaskPreparationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class BenchmarkTaskPreparationFailureReason(StrEnum):
    UNKNOWN_TASK_ID = "unknown_task_id"


class BenchmarkTaskPreparationSuccess(BaseModel):
    """One unchanged loaded task selected for one existing baseline identity."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkTaskPreparationFormatIdentity
    outcome: BenchmarkTaskPreparationOutcome
    source_load_result: InstanceOf[BenchmarkSuiteJsonLoadSuccess]
    baseline_identity: BenchmarkBaselineIdentity
    selected_task: InstanceOf[BenchmarkTask]

    @model_validator(mode="after")
    def validate_success(self) -> BenchmarkTaskPreparationSuccess:
        _validate_common(
            self.format_identity,
            self.outcome,
            BenchmarkTaskPreparationOutcome.SUCCEEDED,
        )
        decoding_result = self.source_load_result.decoding_result
        if not isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess):
            raise ValueError("benchmark task preparation success requires a decoded suite")
        matching_tasks = tuple(
            task
            for task in decoding_result.suite.tasks
            if task.task_id == self.selected_task.task_id
        )
        if len(matching_tasks) != 1 or matching_tasks[0] is not self.selected_task:
            raise ValueError("prepared benchmark task must be the unchanged selected suite task")
        return self


class BenchmarkTaskPreparationFailure(BaseModel):
    """Closed evidence for an explicit task ID absent from a decoded suite."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkTaskPreparationFormatIdentity
    outcome: BenchmarkTaskPreparationOutcome
    reason: BenchmarkTaskPreparationFailureReason
    source_load_result: InstanceOf[BenchmarkSuiteJsonLoadSuccess]
    baseline_identity: BenchmarkBaselineIdentity
    requested_task_id: str = Field(
        min_length=1,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
    )
    available_task_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_failure(self) -> BenchmarkTaskPreparationFailure:
        _validate_common(self.format_identity, self.outcome, BenchmarkTaskPreparationOutcome.FAILED)
        if self.reason is not BenchmarkTaskPreparationFailureReason.UNKNOWN_TASK_ID:
            raise ValueError("benchmark task preparation requires the supported failure reason")
        decoding_result = self.source_load_result.decoding_result
        if not isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess):
            raise ValueError("unknown task evidence requires a decoded suite")
        suite_task_ids = tuple(task.task_id for task in decoding_result.suite.tasks)
        if self.available_task_ids != suite_task_ids:
            raise ValueError("unknown task evidence must list every canonical suite task ID")
        if self.requested_task_id in suite_task_ids:
            raise ValueError("unknown task evidence requires a task ID absent from the suite")
        return self


def _validate_common(
    format_identity: BenchmarkTaskPreparationFormatIdentity,
    outcome: BenchmarkTaskPreparationOutcome,
    expected_outcome: BenchmarkTaskPreparationOutcome,
) -> None:
    if format_identity != CANONICAL_BENCHMARK_TASK_PREPARATION_V1:
        raise ValueError("benchmark task preparation requires the supported format identity")
    if outcome is not expected_outcome:
        message = f"benchmark task preparation requires the {expected_outcome.value} outcome"
        raise ValueError(message)
