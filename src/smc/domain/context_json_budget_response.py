"""Closed evidence contracts for the fail-closed JSON budget response."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.context_json_accounting import (
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
)


class ContextJsonBudgetResponseIdentity(BaseModel):
    """Stable name and version of one JSON budget-response contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1 = ContextJsonBudgetResponseIdentity(
    name="fail_closed_context_json_budget_response",
    version=1,
)


class ContextJsonBudgetExceededFailure(BaseModel):
    """Terminal response retaining one exact successful over-budget accounting."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    response_identity: ContextJsonBudgetResponseIdentity
    source_accounting: InstanceOf[ContextJsonTokenAccounting]

    @model_validator(mode="after")
    def validate_failure(self) -> ContextJsonBudgetExceededFailure:
        if self.response_identity != FAIL_CLOSED_CONTEXT_JSON_BUDGET_RESPONSE_V1:
            raise ValueError("JSON budget failure requires the supported response identity")
        if self.source_accounting.budget_outcome is not ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET:
            raise ValueError("JSON budget failure requires exceeds-budget accounting")
        return self
