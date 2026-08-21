"""Report one accepted exact cross-baseline human-score comparison."""

from smc.application.compare_cross_baseline_human_scores import (
    CrossBaselineHumanScoreComparator,
    CrossBaselineHumanScoreComparisonResult,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.cross_baseline_human_score_comparison import CrossBaselineHumanScoreComparison
from smc.domain.cross_baseline_human_score_comparison_report import (
    CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_REPORT_V1,
    CrossBaselineHumanScoreComparisonReport,
)

type CrossBaselineHumanScoreComparisonReportProductionResult = (
    CrossBaselineHumanScoreComparisonReport | CrossBaselineHumanScoreComparisonResult
)


class CrossBaselineHumanScoreComparisonReportProducer:
    def __init__(self, comparator: CrossBaselineHumanScoreComparator) -> None:
        self._comparator = comparator

    def produce(
        self,
        reference_baseline: BenchmarkBaselineIdentity,
        reference_run_id: str,
        candidate_baseline: BenchmarkBaselineIdentity,
        candidate_run_id: str,
    ) -> CrossBaselineHumanScoreComparisonReportProductionResult:
        comparison = self._comparator.compare(
            reference_baseline,
            reference_run_id,
            candidate_baseline,
            candidate_run_id,
        )
        if not isinstance(comparison, CrossBaselineHumanScoreComparison):
            return comparison
        return CrossBaselineHumanScoreComparisonReport(
            format_identity=CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_REPORT_V1,
            comparison=comparison,
        )
