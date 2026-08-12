"""Closed Phase 5 contract for task-keyed observations over one benchmark suite."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.benchmark_retrieval import BenchmarkRetrievalObservation
from smc.domain.benchmark_suite import BenchmarkSuite


class BenchmarkRetrievalObservationSetFormatIdentity(BaseModel):
    """Stable name and version of one retrieval-observation-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1 = BenchmarkRetrievalObservationSetFormatIdentity(
    name="canonical_benchmark_retrieval_observation_set",
    version=1,
)


class BenchmarkTaskRetrievalObservation(BaseModel):
    """One explicit benchmark task ID and its unchanged retrieval observation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    observation: BenchmarkRetrievalObservation


class BenchmarkRetrievalObservationSet(BaseModel):
    """Exact task-keyed retrieval observations for one explicitly supplied suite."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkRetrievalObservationSetFormatIdentity
    source_suite: BenchmarkSuite
    task_observations: tuple[BenchmarkTaskRetrievalObservation, ...] = Field(min_length=1)

    @field_validator("task_observations")
    @classmethod
    def order_unique_task_observations(
        cls,
        task_observations: tuple[BenchmarkTaskRetrievalObservation, ...],
    ) -> tuple[BenchmarkTaskRetrievalObservation, ...]:
        task_ids = tuple(item.task_id for item in task_observations)
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("benchmark retrieval observation task IDs must be unique")
        return tuple(sorted(task_observations, key=lambda item: item.task_id))

    @model_validator(mode="after")
    def validate_contract(self) -> BenchmarkRetrievalObservationSet:
        if self.format_identity != CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1:
            raise ValueError(
                "benchmark retrieval observation set requires the supported format identity"
            )

        suite_task_ids = tuple(task.task_id for task in self.source_suite.tasks)
        observation_task_ids = tuple(item.task_id for item in self.task_observations)
        if observation_task_ids != suite_task_ids:
            raise ValueError(
                "benchmark retrieval observations must cover suite task IDs exactly once"
            )
        return self
