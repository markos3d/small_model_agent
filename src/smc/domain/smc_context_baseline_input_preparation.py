"""Closed Phase 5 input contract over exact Phase 4 JSON accounting."""

from __future__ import annotations

from enum import StrEnum
from typing import cast

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.context_json_accounting import (
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
)
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.scan import RepositoryScanSnapshot
from smc.domain.smc_context_baseline_plan import (
    SmcContextBaselinePlanDecodingSuccess,
    SmcContextBaselinePlanEntry,
    SmcContextBaselinePlanLoadSuccess,
)


class SmcContextBaselineInputPreparationFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1 = (
    SmcContextBaselineInputPreparationFormatIdentity(
        name="canonical_smc_context_baseline_input_preparation", version=1
    )
)


class SmcContextBaselineInputPreparationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class SmcContextBaselineInputPreparationFailureReason(StrEnum):
    UNSUPPORTED_BASELINE_IDENTITY = "unsupported_baseline_identity"
    PLAN_SUITE_MISMATCH = "plan_suite_mismatch"
    PLAN_TASK_COVERAGE_MISMATCH = "plan_task_coverage_mismatch"
    PLAN_REPOSITORY_REVISION_MISMATCH = "plan_repository_revision_mismatch"
    INVALID_REPOSITORY_REVISION = "invalid_repository_revision"
    REPOSITORY_REVISION_MISMATCH = "repository_revision_mismatch"
    REPOSITORY_SCAN_MISMATCH = "repository_scan_mismatch"
    TASK_CONTEXT_MISMATCH = "task_context_mismatch"
    CONTEXT_NOT_WITHIN_BUDGET = "context_not_within_budget"


class SmcContextBaselineInputPreparationSuccess(BaseModel):
    """Exact rendered JSON input retaining complete Phase 4 evidence by identity."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: SmcContextBaselineInputPreparationFormatIdentity
    outcome: SmcContextBaselineInputPreparationOutcome
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]
    source_plan_load: InstanceOf[SmcContextBaselinePlanLoadSuccess]
    selected_entry: InstanceOf[SmcContextBaselinePlanEntry]
    source_scan_snapshot: InstanceOf[RepositoryScanSnapshot]
    repository_id: str = Field(min_length=1, strict=True)
    source_context_accounting: InstanceOf[ContextJsonTokenAccounting]
    repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)
    baseline_input: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_success(self) -> SmcContextBaselineInputPreparationSuccess:
        if self.format_identity != CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1:
            raise ValueError("SMC context preparation requires the supported identity")
        if self.outcome is not SmcContextBaselineInputPreparationOutcome.SUCCEEDED:
            raise ValueError("SMC context preparation success requires succeeded outcome")
        if self.source_preparation.baseline_identity is not (
            BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET
        ):
            raise ValueError("SMC context input requires its baseline identity")
        if self.repository_revision != self.source_preparation.selected_task.repository_version:
            raise ValueError("SMC context input requires the prepared repository revision")
        decoding = self.source_plan_load.decoding_result
        if not isinstance(decoding, SmcContextBaselinePlanDecodingSuccess):
            raise ValueError("SMC context input requires a decoded plan")
        if self.selected_entry not in decoding.plan.tasks:
            raise ValueError("SMC context input requires a selected plan entry")
        if self.selected_entry.task_id != self.source_preparation.selected_task.task_id:
            raise ValueError("SMC context plan task identity is inconsistent")
        if self.selected_entry.repository_version != self.repository_revision:
            raise ValueError("SMC context plan revision is inconsistent")
        if self.source_scan_snapshot.scan.repository_id != self.repository_id:
            raise ValueError("SMC context scan repository identity is inconsistent")
        if (
            self.source_context_accounting.budget_outcome
            is not ContextJsonBudgetOutcomeCode.WITHIN_BUDGET
        ):
            raise ValueError("SMC context input requires within-budget accounting")
        rendered = self.source_context_accounting.source_rendered_context
        task_section = cast(
            SerializedContextTaskSection,
            rendered.source_context_sections.sections[0],
        )
        if task_section.task_text != self.source_preparation.selected_task.prompt:
            raise ValueError("SMC context input requires the exact benchmark task")
        if self.baseline_input != rendered.text:
            raise ValueError("SMC context input must preserve exact rendered JSON text")
        return self


class SmcContextBaselineInputPreparationFailure(BaseModel):
    """Sanitized closed evidence for a rejected final SMC context binding."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: SmcContextBaselineInputPreparationFormatIdentity
    outcome: SmcContextBaselineInputPreparationOutcome
    reason: SmcContextBaselineInputPreparationFailureReason
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]

    @model_validator(mode="after")
    def validate_failure(self) -> SmcContextBaselineInputPreparationFailure:
        if self.format_identity != CANONICAL_SMC_CONTEXT_BASELINE_INPUT_PREPARATION_V1:
            raise ValueError("SMC context preparation requires the supported identity")
        if self.outcome is not SmcContextBaselineInputPreparationOutcome.FAILED:
            raise ValueError("SMC context preparation failure requires failed outcome")
        return self
