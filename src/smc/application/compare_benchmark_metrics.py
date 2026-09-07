"""Compare two stored-run reports without model execution or evidence mutation."""

from __future__ import annotations

from smc.application.produce_benchmark_metrics_report import BenchmarkMetricsReportProducer
from smc.domain.benchmark_metrics_comparison import (
    BenchmarkMetricsComparison,
    BenchmarkMetricsComparisonFailure,
    MeasurementDifference,
    RetrievalRatioDifference,
)
from smc.domain.benchmark_metrics_report import (
    BenchmarkMetricsReport,
    BenchmarkMetricsReportFailure,
    MetricRatio,
    ObservedTotal,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.user_prompt_only_runtime_observation import AvailableRuntimeVersionEvidence


class BenchmarkMetricsComparer:
    def __init__(self, reports: BenchmarkMetricsReportProducer) -> None:
        self._reports = reports

    def compare(
        self,
        reference_baseline: BenchmarkBaselineIdentity,
        reference_run_id: str,
        candidate_baseline: BenchmarkBaselineIdentity,
        candidate_run_id: str,
    ) -> BenchmarkMetricsComparison | BenchmarkMetricsComparisonFailure:
        if (reference_baseline, reference_run_id) == (candidate_baseline, candidate_run_id):
            return BenchmarkMetricsComparisonFailure(reason="same_source")
        reference = self._reports.produce(reference_baseline, reference_run_id)
        if isinstance(reference, BenchmarkMetricsReportFailure):
            return BenchmarkMetricsComparisonFailure(
                reason="source_unavailable", source_role="reference", source_reason=reference.reason
            )
        candidate = self._reports.produce(candidate_baseline, candidate_run_id)
        if isinstance(candidate, BenchmarkMetricsReportFailure):
            return BenchmarkMetricsComparisonFailure(
                reason="source_unavailable", source_role="candidate", source_reason=candidate.reason
            )
        return compare_metrics_reports(reference, candidate)


def compare_metrics_reports(
    reference: BenchmarkMetricsReport, candidate: BenchmarkMetricsReport
) -> BenchmarkMetricsComparison | BenchmarkMetricsComparisonFailure:
    if (reference.baseline_identity, reference.run_id) == (
        candidate.baseline_identity,
        candidate.run_id,
    ):
        return BenchmarkMetricsComparisonFailure(reason="same_source")
    if (
        reference.suite_sha256 != candidate.suite_sha256
        or reference.suite_id != candidate.suite_id
        or tuple(task.task_id for task in reference.tasks)
        != tuple(task.task_id for task in candidate.tasks)
    ):
        return BenchmarkMetricsComparisonFailure(reason="different_suite")
    if reference.model_checkpoint != candidate.model_checkpoint:
        return BenchmarkMetricsComparisonFailure(reason="different_checkpoint")
    # API usage does not identify a tokenizer. Matching complete reported runtime evidence
    # is the minimum available comparison condition; hardware equivalence is not inferred.
    runtime_matches = all(
        isinstance(left.runtime.version_evidence, AvailableRuntimeVersionEvidence)
        and left.runtime == right.runtime
        for left, right in zip(reference.tasks, candidate.tasks, strict=True)
    )
    estimator_matches = all(
        left.context_estimator_identity is not None
        and left.context_estimator_identity == right.context_estimator_identity
        for left, right in zip(reference.tasks, candidate.tasks, strict=True)
    )
    a, b = reference.summary, candidate.summary

    def ratio(name: str) -> RetrievalRatioDifference:
        return _ratio_difference(
            getattr(a.retrieval, name) if a.retrieval is not None else None,
            getattr(b.retrieval, name) if b.retrieval is not None else None,
        )

    return BenchmarkMetricsComparison(
        reference=reference,
        candidate=candidate,
        elapsed_time_ms=_difference(a.elapsed_time_ms, b.elapsed_time_ms, runtime_matches),
        prompt_tokens=_difference(a.prompt_tokens, b.prompt_tokens, runtime_matches),
        generated_tokens=_difference(a.generated_tokens, b.generated_tokens, runtime_matches),
        total_tokens=_difference(a.total_tokens, b.total_tokens, runtime_matches),
        context_estimated_tokens=(
            _difference(a.context_estimated_tokens, b.context_estimated_tokens, True)
            if estimator_matches
            else MeasurementDifference(
                candidate_minus_reference=None, unavailable_reason="different_estimators"
            )
        ),
        additional_context_utf8_bytes=b.additional_context_utf8_bytes
        - a.additional_context_utf8_bytes,
        selected_file_precision=ratio("selected_file_precision"),
        required_artifact_recall=ratio("required_artifact_recall"),
        forbidden_artifact_inclusion=ratio("forbidden_artifact_inclusion"),
        required_knowledge_inclusion=ratio("required_knowledge_inclusion"),
        approved_pattern_inclusion=ratio("approved_pattern_inclusion"),
    )


def _difference(
    reference: ObservedTotal, candidate: ObservedTotal, runtime_matches: bool
) -> MeasurementDifference:
    if (
        reference.unavailable_task_count
        or candidate.unavailable_task_count
        or reference.total is None
        or candidate.total is None
    ):
        return MeasurementDifference(
            candidate_minus_reference=None, unavailable_reason="incomplete_measurements"
        )
    if not runtime_matches:
        return MeasurementDifference(
            candidate_minus_reference=None, unavailable_reason="runtime_not_comparable"
        )
    return MeasurementDifference(candidate_minus_reference=candidate.total - reference.total)


def _ratio_difference(
    reference: MetricRatio | None, candidate: MetricRatio | None
) -> RetrievalRatioDifference:
    if reference is None or candidate is None:
        return RetrievalRatioDifference(
            reference=reference,
            candidate=candidate,
            numerator=None,
            denominator=None,
            unavailable_reason="unavailable_retrieval",
        )
    if not reference.denominator_count or not candidate.denominator_count:
        return RetrievalRatioDifference(
            reference=reference,
            candidate=candidate,
            numerator=None,
            denominator=None,
            unavailable_reason="zero_denominator",
        )
    return RetrievalRatioDifference(
        reference=reference,
        candidate=candidate,
        numerator=candidate.numerator_count * reference.denominator_count
        - reference.numerator_count * candidate.denominator_count,
        denominator=candidate.denominator_count * reference.denominator_count,
        unavailable_reason=None,
    )
