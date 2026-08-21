"""Produce a score-only report from one stored contextual completed sheet."""

from __future__ import annotations

import re

from smc.application.store_contextual_human_scoring import (
    ContextualHumanScoringStorageCoordinator,
    GetContextualCompletedHumanScoringSheetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace import CONTEXTUAL_BASELINE_RUN_ID_PATTERN
from smc.domain.contextual_human_scoring_report import (
    CANONICAL_CONTEXTUAL_HUMAN_SCORING_REPORT_V1,
    ContextualHumanScoringReport,
    ContextualHumanScoringReportFailure,
    ContextualHumanScoringReportFailureReason,
    ContextualHumanScoringReportOutcome,
    ContextualHumanScoringReportTaskScore,
)
from smc.domain.contextual_human_scoring_sheet import validate_contextual_human_scoring_baseline
from smc.domain.contextual_human_scoring_storage import (
    ContextualCompletedHumanScoringSheetFound,
    ContextualCompletedHumanScoringSheetNotFound,
    ContextualHumanScoringStorageFailure,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT

type ContextualHumanScoringReportProductionResult = (
    ContextualHumanScoringReport
    | ContextualHumanScoringReportFailure
    | ContextualCompletedHumanScoringSheetNotFound
    | ContextualHumanScoringStorageFailure
)


class ContextualHumanScoringReportProducer:
    def __init__(self, storage: ContextualHumanScoringStorageCoordinator) -> None:
        self._storage = storage

    def produce(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> ContextualHumanScoringReportProductionResult:
        validate_contextual_human_scoring_baseline(baseline)
        if re.fullmatch(CONTEXTUAL_BASELINE_RUN_ID_PATTERN, run_id) is None:
            return ContextualHumanScoringReportFailure(
                format_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_REPORT_V1,
                outcome=ContextualHumanScoringReportOutcome.FAILED,
                reason=ContextualHumanScoringReportFailureReason.INVALID_RUN_ID,
                baseline_identity=baseline,
            )
        lookup = self._storage.get(
            GetContextualCompletedHumanScoringSheetRequest(
                baseline_identity=baseline, run_id=run_id
            )
        )
        if not isinstance(lookup, ContextualCompletedHumanScoringSheetFound):
            return lookup
        completed = lookup.completed_sheet
        evidence = completed.source_trace_document.evidence
        suite = evidence.source_suite
        return ContextualHumanScoringReport(
            format_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_REPORT_V1,
            baseline_identity=baseline,
            run_id=evidence.run_id,
            suite_id=suite.suite_id,
            model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
            source_completed_sheet=completed,
            task_scores=tuple(
                ContextualHumanScoringReportTaskScore(
                    task_id=task.task_id,
                    category=task.category,
                    source_task_scores=source_score,
                )
                for task, source_score in zip(suite.tasks, completed.task_scores, strict=True)
            ),
        )
