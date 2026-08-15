"""Prepare exactly one explicitly selected loaded benchmark task for one baseline."""

from __future__ import annotations

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import (
    BenchmarkSuiteJsonDecodingFailure,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import (
    CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
    BenchmarkTaskPreparationFailure,
    BenchmarkTaskPreparationFailureReason,
    BenchmarkTaskPreparationOutcome,
    BenchmarkTaskPreparationSuccess,
)

type BenchmarkTaskPreparationResult = (
    BenchmarkTaskPreparationSuccess
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class DeterministicBenchmarkTaskPreparer:
    """Select one task without executing its baseline or adding runner configuration."""

    def prepare(
        self,
        load_result: BenchmarkSuiteJsonLoadSuccess,
        task_id: str,
        baseline_identity: BenchmarkBaselineIdentity,
    ) -> BenchmarkTaskPreparationResult:
        decoding_result = load_result.decoding_result
        if isinstance(decoding_result, BenchmarkSuiteJsonDecodingFailure):
            return decoding_result
        assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)

        selected_task = next(
            (task for task in decoding_result.suite.tasks if task.task_id == task_id),
            None,
        )
        if selected_task is None:
            return BenchmarkTaskPreparationFailure(
                format_identity=CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
                outcome=BenchmarkTaskPreparationOutcome.FAILED,
                reason=BenchmarkTaskPreparationFailureReason.UNKNOWN_TASK_ID,
                source_load_result=load_result,
                baseline_identity=baseline_identity,
                requested_task_id=task_id,
                available_task_ids=tuple(task.task_id for task in decoding_result.suite.tasks),
            )

        return BenchmarkTaskPreparationSuccess(
            format_identity=CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
            outcome=BenchmarkTaskPreparationOutcome.SUCCEEDED,
            source_load_result=load_result,
            baseline_identity=baseline_identity,
            selected_task=selected_task,
        )
