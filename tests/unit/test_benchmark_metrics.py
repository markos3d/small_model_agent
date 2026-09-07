from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.compare_benchmark_metrics import compare_metrics_reports
from smc.application.produce_benchmark_metrics_report import BenchmarkMetricsReportProducer
from smc.application.store_contextual_trace_set import ContextualTraceSetStorageCoordinator
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.benchmark_metrics_comparison import (
    BenchmarkMetricsComparison,
    BenchmarkMetricsComparisonFailure,
)
from smc.domain.benchmark_metrics_report import (
    BenchmarkMetricsReport,
    BenchmarkMetricsReportFailure,
    BenchmarkTaskMetrics,
    MetricRatio,
    RetrievalMetrics,
    sum_observed,
    summarize_task_metrics,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.context_json_accounting import ContextJsonTokenEstimatorIdentity
from tests.unit.test_user_prompt_only_trace_set import _trace_set


class _TraceSource:
    def get(self, run_id):
        return _trace_set(run_id)


class _BrokenSource:
    def get(self, *args):
        raise RuntimeError("private source path and credential")


def _report() -> BenchmarkMetricsReport:
    result = BenchmarkMetricsReportProducer(
        UserPromptOnlyTraceSetStorageCoordinator(_TraceSource()),
        ContextualTraceSetStorageCoordinator(_BrokenSource()),
    ).produce(BenchmarkBaselineIdentity.USER_PROMPT_ONLY, "reference")
    assert isinstance(result, BenchmarkMetricsReport)
    return result


def _replace_tasks(report, tasks, **updates):
    return BenchmarkMetricsReport(
        **{
            **dict(report),
            "tasks": tasks,
            "summary": summarize_task_metrics(tasks),
            **updates,
        }
    )


def test_missing_observations_are_not_zero_and_failure_is_counted() -> None:
    report = _report()
    assert report.summary.succeeded_task_count == 1
    assert report.summary.failed_task_count == 1
    assert report.summary.prompt_tokens.observed_task_count == 1
    assert report.summary.prompt_tokens.unavailable_task_count == 1
    assert sum_observed((None, None)).total is None
    assert sum_observed((0, None)).total == 0
    assert sum_observed((0, None)).unavailable_task_count == 1


def test_summary_and_ratios_reject_fabricated_counts() -> None:
    report = _report()
    with pytest.raises(ValidationError, match="summary"):
        BenchmarkMetricsReport(
            **{
                **dict(report),
                "summary": report.summary.model_copy(update={"succeeded_task_count": 999}),
            }
        )
    with pytest.raises(ValidationError):
        MetricRatio(numerator_count=2, denominator_count=1)
    with pytest.raises(ValidationError):
        BenchmarkTaskMetrics(**{**dict(report.tasks[0]), "retrieval": None})


def test_storage_exception_is_sanitized() -> None:
    result = BenchmarkMetricsReportProducer(
        UserPromptOnlyTraceSetStorageCoordinator(_BrokenSource()),
        ContextualTraceSetStorageCoordinator(_BrokenSource()),
    ).produce(BenchmarkBaselineIdentity.USER_PROMPT_ONLY, "run")
    assert isinstance(result, BenchmarkMetricsReportFailure)
    assert result.reason == "storage_unavailable"
    assert "private" not in result.model_dump_json()


def test_comparison_rejects_partial_suite_and_preserves_missing_measurements() -> None:
    reference = _report()
    candidate = _replace_tasks(reference, reference.tasks, run_id="candidate")
    result = compare_metrics_reports(reference, candidate)
    assert isinstance(result, BenchmarkMetricsComparison)
    assert result.prompt_tokens.candidate_minus_reference is None
    assert result.prompt_tokens.unavailable_reason == "incomplete_measurements"
    assert result.selected_file_precision.unavailable_reason == "zero_denominator"
    assert result.required_artifact_recall.numerator == 0
    assert result.required_artifact_recall.denominator > 0
    partial = _replace_tasks(candidate, candidate.tasks[:1])
    rejected = compare_metrics_reports(reference, partial)
    assert isinstance(rejected, BenchmarkMetricsComparisonFailure)
    assert rejected.reason == "different_suite"


def test_comparison_uses_exact_signed_ratio_arithmetic_and_complete_totals() -> None:
    initial = _report()
    first = next(task for task in initial.tasks if task.invocation_outcome == "succeeded")
    tasks = tuple(first.model_copy(update={"task_id": task.task_id}) for task in initial.tasks)
    reference = _replace_tasks(initial, tasks)
    retrieval = RetrievalMetrics(
        **{
            name: MetricRatio(numerator_count=2, denominator_count=3)
            for name in RetrievalMetrics.model_fields
        }
    )
    candidates = tuple(task.model_copy(update={"retrieval": retrieval}) for task in tasks)
    candidate = _replace_tasks(reference, candidates, run_id="candidate")
    result = compare_metrics_reports(reference, candidate)
    assert isinstance(result, BenchmarkMetricsComparison)
    assert result.prompt_tokens.candidate_minus_reference == 0
    # Reference recall is zero; candidate has 4/6 evidence after micro-aggregation.
    ratio = result.required_artifact_recall
    assert ratio.numerator == 4 * ratio.reference.denominator_count
    assert ratio.denominator == 6 * ratio.reference.denominator_count
    reverse = compare_metrics_reports(candidate, reference)
    assert isinstance(reverse, BenchmarkMetricsComparison)
    assert reverse.required_artifact_recall.numerator == -ratio.numerator
    assert reverse.required_artifact_recall.denominator == ratio.denominator


def test_runtime_mismatch_blocks_runtime_differences_but_keeps_retrieval() -> None:
    initial = _report()
    first = next(task for task in initial.tasks if task.invocation_outcome == "succeeded")
    tasks = tuple(first.model_copy(update={"task_id": task.task_id}) for task in initial.tasks)
    reference = _replace_tasks(initial, tasks)
    version = first.runtime.version_evidence.model_copy(
        update={
            "runtime_version": "0.24.0",
            "system_fingerprint": "vllm-0.24.0-094eac01",
        }
    )
    runtime = first.runtime.model_copy(update={"version_evidence": version})
    candidate = _replace_tasks(
        reference,
        tuple(task.model_copy(update={"runtime": runtime}) for task in tasks),
        run_id="candidate",
    )
    result = compare_metrics_reports(reference, candidate)
    assert isinstance(result, BenchmarkMetricsComparison)
    assert result.prompt_tokens.unavailable_reason == "runtime_not_comparable"
    assert result.elapsed_time_ms.unavailable_reason == "runtime_not_comparable"
    assert result.required_artifact_recall.numerator == 0


def test_context_estimates_require_matching_estimators_and_complete_measurements() -> None:
    initial = _report()
    estimator = ContextJsonTokenEstimatorIdentity(name="test_context_estimator", version=1)
    tasks = tuple(
        task.model_copy(
            update={
                "context_estimator_identity": estimator,
                "context_estimated_tokens": 10,
            }
        )
        for task in initial.tasks
    )
    reference = _replace_tasks(
        initial, tasks, baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET
    )
    candidate = _replace_tasks(
        reference,
        tuple(
            task.model_copy(
                update={
                    "context_estimated_tokens": 15,
                }
            )
            for task in tasks
        ),
        run_id="candidate",
    )
    result = compare_metrics_reports(reference, candidate)
    assert isinstance(result, BenchmarkMetricsComparison)
    assert result.context_estimated_tokens.candidate_minus_reference == 5 * len(tasks)
    different = _replace_tasks(
        candidate,
        tuple(
            task.model_copy(
                update={
                    "context_estimator_identity": estimator.model_copy(update={"version": 2}),
                }
            )
            for task in candidate.tasks
        ),
    )
    rejected = compare_metrics_reports(reference, different)
    assert isinstance(rejected, BenchmarkMetricsComparison)
    assert rejected.context_estimated_tokens.unavailable_reason == "different_estimators"


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("run_id", "reference", "same_source"),
        ("suite_sha256", "0" * 64, "different_suite"),
        ("suite_id", "different-suite", "different_suite"),
    ],
)
def test_comparison_checks_source_and_full_suite_identity(field, value, reason) -> None:
    reference = _report()
    candidate = _replace_tasks(reference, reference.tasks, **{"run_id": "candidate", field: value})
    result = compare_metrics_reports(reference, candidate)
    assert isinstance(result, BenchmarkMetricsComparisonFailure)
    assert result.reason == reason
