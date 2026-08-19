"""Bind exact successful Phase 4 JSON accounting to one benchmark task."""

from __future__ import annotations

import re
from typing import cast

from smc.application.prepare_benchmark_task import BenchmarkTaskPreparationResult
from smc.application.respond_to_context_json_budget import ContextJsonBudgetResponseResult
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_task_preparation import (
    BenchmarkTaskPreparationFailure,
    BenchmarkTaskPreparationSuccess,
)
from smc.domain.context_json_accounting import (
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
)
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.smc_context_baseline_input_preparation import (
    CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1,
    SmcContextBaselineInputPreparationFailure,
    SmcContextBaselineInputPreparationFailureReason,
    SmcContextBaselineInputPreparationOutcome,
    SmcContextBaselineInputPreparationSuccess,
)

type SmcContextBaselineInputPreparationResult = (
    SmcContextBaselineInputPreparationSuccess
    | SmcContextBaselineInputPreparationFailure
    | ContextJsonBudgetResponseResult
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class DeterministicSmcContextBaselineInputPreparer:
    def prepare(
        self,
        preparation: BenchmarkTaskPreparationResult,
        context_result: ContextJsonBudgetResponseResult,
        repository_revision: str,
    ) -> SmcContextBaselineInputPreparationResult:
        if not isinstance(preparation, BenchmarkTaskPreparationSuccess):
            return preparation
        if preparation.baseline_identity is not BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY,
            )
        if (
            not isinstance(repository_revision, str)
            or re.fullmatch(r"[0-9a-f]{40}", repository_revision) is None
        ):
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.INVALID_REPOSITORY_REVISION,
            )
        if repository_revision != preparation.selected_task.repository_version:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH,
            )
        if not isinstance(context_result, ContextJsonTokenAccounting):
            return context_result
        if context_result.budget_outcome is not ContextJsonBudgetOutcomeCode.WITHIN_BUDGET:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.CONTEXT_NOT_WITHIN_BUDGET,
            )
        rendered = context_result.source_rendered_context
        task_section = cast(
            SerializedContextTaskSection,
            rendered.source_context_sections.sections[0],
        )
        if task_section.task_text != preparation.selected_task.prompt:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.TASK_CONTEXT_MISMATCH,
            )
        return SmcContextBaselineInputPreparationSuccess(
            format_identity=CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1,
            outcome=SmcContextBaselineInputPreparationOutcome.SUCCEEDED,
            source_preparation=preparation,
            source_context_accounting=context_result,
            repository_revision=repository_revision,
            baseline_input=rendered.text,
        )


def _failure(
    preparation: BenchmarkTaskPreparationSuccess,
    reason: SmcContextBaselineInputPreparationFailureReason,
) -> SmcContextBaselineInputPreparationFailure:
    return SmcContextBaselineInputPreparationFailure(
        format_identity=CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1,
        outcome=SmcContextBaselineInputPreparationOutcome.FAILED,
        reason=reason,
        source_preparation=preparation,
    )
