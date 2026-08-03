"""Closed evidence contracts for the fail-closed Markdown budget response."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.context_markdown_accounting import (
    ContextMarkdownBudgetOutcomeCode,
    ContextMarkdownTokenAccounting,
)


class ContextMarkdownBudgetResponseIdentity(BaseModel):
    """Stable name and version of one Markdown budget-response contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1 = ContextMarkdownBudgetResponseIdentity(
    name="fail_closed_context_markdown_budget_response",
    version=1,
)


class ContextMarkdownBudgetExceededFailure(BaseModel):
    """Terminal response retaining one exact successful over-budget accounting."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    response_identity: ContextMarkdownBudgetResponseIdentity
    source_accounting: InstanceOf[ContextMarkdownTokenAccounting]

    @model_validator(mode="after")
    def validate_failure(self) -> ContextMarkdownBudgetExceededFailure:
        if self.response_identity != FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1:
            raise ValueError("Markdown budget failure requires the supported response identity")
        if (
            self.source_accounting.budget_outcome
            is not ContextMarkdownBudgetOutcomeCode.EXCEEDS_BUDGET
        ):
            raise ValueError("Markdown budget failure requires exceeds-budget accounting")
        return self
