"""Deterministically score every retrieval observation in one benchmark suite."""

from __future__ import annotations

from smc.application.score_benchmark_retrieval import DeterministicBenchmarkRetrievalScorer
from smc.domain.benchmark_observation_set import BenchmarkRetrievalObservationSet
from smc.domain.benchmark_score_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1,
    BenchmarkRetrievalScoreSet,
    BenchmarkTaskRetrievalScore,
)


class DeterministicBenchmarkSuiteRetrievalScorer:
    """Apply the existing exact scorer independently in canonical suite order."""

    def score(
        self,
        observation_set: BenchmarkRetrievalObservationSet,
    ) -> BenchmarkRetrievalScoreSet:
        task_scores = tuple(
            BenchmarkTaskRetrievalScore(
                task_id=task.task_id,
                score=DeterministicBenchmarkRetrievalScorer().score(
                    task,
                    task_observation.observation,
                ),
            )
            for task, task_observation in zip(
                observation_set.source_suite.tasks,
                observation_set.task_observations,
                strict=True,
            )
        )
        return BenchmarkRetrievalScoreSet(
            format_identity=CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1,
            source_observation_set=observation_set,
            task_scores=task_scores,
        )
