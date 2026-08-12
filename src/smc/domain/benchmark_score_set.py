"""Closed Phase 5 contract for task-keyed retrieval scores over one observation set."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.benchmark_observation_set import BenchmarkRetrievalObservationSet
from smc.domain.benchmark_retrieval import BenchmarkRetrievalScore


class BenchmarkRetrievalScoreSetFormatIdentity(BaseModel):
    """Stable name and version of one retrieval-score-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1 = BenchmarkRetrievalScoreSetFormatIdentity(
    name="canonical_benchmark_retrieval_score_set",
    version=1,
)


class BenchmarkTaskRetrievalScore(BaseModel):
    """One benchmark task ID and its unchanged exact retrieval score."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    score: BenchmarkRetrievalScore

    @model_validator(mode="after")
    def validate_task_identity(self) -> BenchmarkTaskRetrievalScore:
        if self.task_id != self.score.source_task.task_id:
            raise ValueError("benchmark retrieval score task ID must match its source task")
        return self


class BenchmarkRetrievalScoreSet(BaseModel):
    """Exact task-keyed retrieval scores for one supplied observation set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkRetrievalScoreSetFormatIdentity
    source_observation_set: BenchmarkRetrievalObservationSet
    task_scores: tuple[BenchmarkTaskRetrievalScore, ...] = Field(min_length=1)

    @field_validator("task_scores")
    @classmethod
    def order_unique_task_scores(
        cls,
        task_scores: tuple[BenchmarkTaskRetrievalScore, ...],
    ) -> tuple[BenchmarkTaskRetrievalScore, ...]:
        task_ids = tuple(item.task_id for item in task_scores)
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("benchmark retrieval score task IDs must be unique")
        return tuple(sorted(task_scores, key=lambda item: item.task_id))

    @model_validator(mode="after")
    def validate_contract(self) -> BenchmarkRetrievalScoreSet:
        if self.format_identity != CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1:
            raise ValueError("benchmark retrieval score set requires the supported format identity")

        suite_tasks = self.source_observation_set.source_suite.tasks
        observations = self.source_observation_set.task_observations
        task_ids = tuple(task.task_id for task in suite_tasks)
        if tuple(item.task_id for item in self.task_scores) != task_ids:
            raise ValueError("benchmark retrieval scores must cover suite task IDs exactly once")

        for task, observation, task_score in zip(
            suite_tasks,
            observations,
            self.task_scores,
            strict=True,
        ):
            if task_score.score.source_task != task:
                raise ValueError("benchmark retrieval score must preserve its suite task")
            if task_score.score.source_observation != observation.observation:
                raise ValueError("benchmark retrieval score must preserve its task observation")
        return self
