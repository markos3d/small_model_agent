"""Deterministically micro-aggregate the exact counts in one retrieval score set."""

from __future__ import annotations

from smc.domain.benchmark_retrieval import BenchmarkRatioEvidence
from smc.domain.benchmark_retrieval_aggregation import (
    CANONICAL_BENCHMARK_RETRIEVAL_MICRO_AGGREGATION_V1,
    BenchmarkMicroRatioEvidence,
    BenchmarkRetrievalMicroAggregation,
)
from smc.domain.benchmark_score_set import BenchmarkRetrievalScoreSet


class DeterministicBenchmarkRetrievalMicroAggregator:
    """Sum task-level counts independently for all five retrieval metrics."""

    def aggregate(
        self,
        score_set: BenchmarkRetrievalScoreSet,
    ) -> BenchmarkRetrievalMicroAggregation:
        def aggregate_metric(metric_name: str) -> BenchmarkMicroRatioEvidence:
            evidence: tuple[BenchmarkRatioEvidence, ...] = tuple(
                getattr(task_score.score, metric_name) for task_score in score_set.task_scores
            )
            return BenchmarkMicroRatioEvidence(
                numerator_count=sum(item.numerator_count for item in evidence),
                denominator_count=sum(item.denominator_count for item in evidence),
            )

        return BenchmarkRetrievalMicroAggregation(
            aggregation_identity=CANONICAL_BENCHMARK_RETRIEVAL_MICRO_AGGREGATION_V1,
            source_score_set=score_set,
            selected_file_precision=aggregate_metric("selected_file_precision"),
            required_artifact_recall=aggregate_metric("required_artifact_recall"),
            forbidden_artifact_inclusion=aggregate_metric("forbidden_artifact_inclusion"),
            required_knowledge_inclusion=aggregate_metric("required_knowledge_inclusion"),
            approved_pattern_inclusion=aggregate_metric("approved_pattern_inclusion"),
        )
