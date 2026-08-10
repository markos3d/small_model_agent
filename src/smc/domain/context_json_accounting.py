"""Closed evidence contracts for full-packet JSON token accounting."""

from __future__ import annotations

from enum import StrEnum
from typing import cast

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.context_json import RenderedContextJson
from smc.domain.repository_evidence import SerializedRepositoryEvidenceSection


class ContextJsonAccountingIdentity(BaseModel):
    """Stable name and version of one JSON accounting contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_JSON_ACCOUNTING_V1 = ContextJsonAccountingIdentity(
    name="canonical_context_json_accounting",
    version=1,
)


class ContextJsonTokenEstimatorIdentity(BaseModel):
    """Identity of one complete JSON token-estimation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


class ContextJsonTokenEstimationFailureCode(StrEnum):
    """Closed, deterministically ordered invalid estimator evidence codes."""

    INCONSISTENT_ESTIMATOR_IDENTITY = "inconsistent_estimator_identity"
    INCONSISTENT_RENDERED_CONTEXT_EVIDENCE = "inconsistent_rendered_context_evidence"
    MISSING_ESTIMATE = "missing_estimate"
    INVALID_ESTIMATE = "invalid_estimate"
    NEGATIVE_ESTIMATE = "negative_estimate"


class ContextJsonTokenEstimationFailure(BaseModel):
    """Invalid downstream estimator evidence for one exact JSON rendering."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_rendered_context: InstanceOf[RenderedContextJson]
    estimator_identity: ContextJsonTokenEstimatorIdentity
    failure: ContextJsonTokenEstimationFailureCode


class ContextJsonBudgetOutcomeCode(StrEnum):
    """Closed outcomes for complete rendered JSON budget fit."""

    WITHIN_BUDGET = "within_budget"
    EXCEEDS_BUDGET = "exceeds_budget"


class ContextJsonTokenAccounting(BaseModel):
    """Closed full-packet estimate and fit for one exact JSON rendering."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_rendered_context: InstanceOf[RenderedContextJson]
    accounting_identity: ContextJsonAccountingIdentity
    estimator_identity: ContextJsonTokenEstimatorIdentity
    maximum_context_tokens: int = Field(gt=0, strict=True)
    estimated_tokens: int = Field(ge=0, strict=True)
    budget_outcome: ContextJsonBudgetOutcomeCode
    remaining_tokens: int | None = Field(default=None, ge=0, strict=True)
    excess_tokens: int | None = Field(default=None, gt=0, strict=True)

    @model_validator(mode="after")
    def validate_accounting(self) -> ContextJsonTokenAccounting:
        if self.accounting_identity != CANONICAL_CONTEXT_JSON_ACCOUNTING_V1:
            raise ValueError("context JSON accounting requires the supported identity")

        source_maximum = context_json_maximum_context_tokens(self.source_rendered_context)
        if self.maximum_context_tokens != source_maximum:
            raise ValueError(
                "maximum context tokens must preserve the rendered aggregate allocation"
            )

        if self.estimated_tokens <= source_maximum:
            if (
                self.budget_outcome is not ContextJsonBudgetOutcomeCode.WITHIN_BUDGET
                or self.remaining_tokens != source_maximum - self.estimated_tokens
                or self.excess_tokens is not None
            ):
                raise ValueError("within-budget evidence must match estimate and maximum")
        elif (
            self.budget_outcome is not ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET
            or self.remaining_tokens is not None
            or self.excess_tokens != self.estimated_tokens - source_maximum
        ):
            raise ValueError("exceeds-budget evidence must match estimate and maximum")
        return self


def context_json_maximum_context_tokens(source: RenderedContextJson) -> int:
    """Read the authoritative total maximum from the preserved allocation chain."""

    repository_evidence = cast(
        SerializedRepositoryEvidenceSection,
        source.source_context_sections.sections[4],
    )
    handoff = repository_evidence.source_excerpt_plan.source_representation_plan.source_handoff
    return handoff.source_section_budget_allocation.maximum_context_tokens
