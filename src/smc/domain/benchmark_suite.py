"""Closed Phase 5 contract for one deterministic in-memory benchmark suite."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.benchmark_task import BenchmarkTask


class BenchmarkSuiteFormatIdentity(BaseModel):
    """Stable name and version of one benchmark-suite contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_SUITE_V1 = BenchmarkSuiteFormatIdentity(
    name="canonical_benchmark_suite",
    version=1,
)


class BenchmarkSuite(BaseModel):
    """An immutable ordered set of explicitly supplied benchmark tasks."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkSuiteFormatIdentity
    suite_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    tasks: tuple[BenchmarkTask, ...] = Field(min_length=1)

    @field_validator("tasks")
    @classmethod
    def order_unique_tasks(cls, tasks: tuple[BenchmarkTask, ...]) -> tuple[BenchmarkTask, ...]:
        task_ids = tuple(task.task_id for task in tasks)
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("benchmark suite task IDs must be unique")
        return tuple(sorted(tasks, key=lambda task: task.task_id))

    @model_validator(mode="after")
    def validate_format(self) -> BenchmarkSuite:
        if self.format_identity != CANONICAL_BENCHMARK_SUITE_V1:
            raise ValueError("benchmark suite requires the supported format identity")
        return self
