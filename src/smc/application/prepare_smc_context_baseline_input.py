"""Compose one reproducible SMC context baseline input from accepted local evidence."""

from __future__ import annotations

import re
from typing import cast

from smc.application.prepare_benchmark_task import BenchmarkTaskPreparationResult
from smc.application.respond_to_context_json_budget import ContextJsonBudgetResponseResult
from smc.application.run_context_json_use_case import (
    DeterministicContextJsonUseCase,
    RunContextJsonUseCaseRequest,
)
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
from smc.domain.knowledge import KnowledgeItem
from smc.domain.pattern import Pattern
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot
from smc.domain.smc_context_baseline_input_preparation import (
    CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1,
    SmcContextBaselineInputPreparationFailure,
    SmcContextBaselineInputPreparationFailureReason,
    SmcContextBaselineInputPreparationOutcome,
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.smc_context_baseline_plan import (
    SmcContextBaselinePlanDecodingFailure,
    SmcContextBaselinePlanDecodingSuccess,
    SmcContextBaselinePlanLoadFailure,
    SmcContextBaselinePlanLoadResult,
    SmcContextBaselinePlanSuiteMismatch,
    validate_smc_context_plan_against_suite,
)

type SmcContextBaselineInputPreparationResult = (
    SmcContextBaselineInputPreparationSuccess
    | SmcContextBaselineInputPreparationFailure
    | SmcContextBaselinePlanLoadFailure
    | SmcContextBaselinePlanDecodingFailure
    | ContextJsonBudgetResponseResult
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)

_SUITE_REASON = {
    SmcContextBaselinePlanSuiteMismatch.SUITE: (
        SmcContextBaselineInputPreparationFailureReason.PLAN_SUITE_MISMATCH
    ),
    SmcContextBaselinePlanSuiteMismatch.TASK_COVERAGE: (
        SmcContextBaselineInputPreparationFailureReason.PLAN_TASK_COVERAGE_MISMATCH
    ),
    SmcContextBaselinePlanSuiteMismatch.REPOSITORY_REVISION: (
        SmcContextBaselineInputPreparationFailureReason.PLAN_REPOSITORY_REVISION_MISMATCH
    ),
}


class DeterministicSmcContextBaselineInputPreparer:
    """Reconcile accepted evidence and delegate context construction unchanged."""

    def __init__(self, context_use_case: DeterministicContextJsonUseCase) -> None:
        self._context_use_case = context_use_case

    def prepare(
        self,
        preparation: BenchmarkTaskPreparationResult,
        plan_load: SmcContextBaselinePlanLoadResult,
        repository: RepositoryDescriptor,
        scan_snapshot: RepositoryScanSnapshot,
        knowledge_inventory: tuple[KnowledgeItem, ...],
        pattern_inventory: tuple[Pattern, ...],
    ) -> SmcContextBaselineInputPreparationResult:
        if not isinstance(preparation, BenchmarkTaskPreparationSuccess):
            return preparation
        if preparation.baseline_identity is not BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY,
            )
        if isinstance(plan_load, SmcContextBaselinePlanLoadFailure):
            return plan_load
        decoding = plan_load.decoding_result
        if isinstance(decoding, SmcContextBaselinePlanDecodingFailure):
            return decoding
        assert isinstance(decoding, SmcContextBaselinePlanDecodingSuccess)
        suite_mismatch = validate_smc_context_plan_against_suite(
            decoding.plan, preparation.source_load_result
        )
        if suite_mismatch is not None:
            return _failure(preparation, _SUITE_REASON[suite_mismatch])

        entry = next(
            item
            for item in decoding.plan.tasks
            if item.task_id == preparation.selected_task.task_id
        )
        revision = repository.commit_sha
        if revision is None or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.INVALID_REPOSITORY_REVISION,
            )
        if revision != entry.repository_version:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH,
            )
        if scan_snapshot.scan.repository_id != repository.id:
            return _failure(
                preparation,
                SmcContextBaselineInputPreparationFailureReason.REPOSITORY_SCAN_MISMATCH,
            )

        context_result = self._context_use_case.run(
            RunContextJsonUseCaseRequest(
                task_text=preparation.selected_task.prompt,
                artifacts=scan_snapshot.artifacts,
                known_feature_modules=entry.known_feature_modules,
                maximum_included_candidates=entry.maximum_included_candidates,
                maximum_tokens=entry.maximum_tokens,
                model_output_reserve_tokens=entry.model_output_reserve_tokens,
                knowledge_inventory=knowledge_inventory,
                pattern_inventory=pattern_inventory,
                task_intents=entry.task_intents,
                project_stack_versions=entry.project_stack_versions,
            )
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
            source_plan_load=plan_load,
            selected_entry=entry,
            source_scan_snapshot=scan_snapshot,
            repository_id=repository.id,
            source_context_accounting=context_result,
            repository_revision=revision,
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
