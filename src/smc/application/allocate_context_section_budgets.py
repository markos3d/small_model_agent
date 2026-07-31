"""Deterministic allocation of the model context maximum across canonical sections."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import (
    CANONICAL_CONTEXT_SECTION_WEIGHTS,
    PERCENTAGE_LARGEST_REMAINDER_V1,
    ContextSectionBudget,
    ContextSectionBudgetAllocation,
)


class AllocateContextSectionBudgetsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    maximum_tokens: int = Field(gt=0, strict=True)
    model_output_reserve_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_reserve(self) -> AllocateContextSectionBudgetsRequest:
        if self.model_output_reserve_tokens >= self.maximum_tokens:
            raise ValueError("model output reserve must be smaller than maximum tokens")
        return self


class DeterministicContextSectionBudgetAllocator:
    """Apply the versioned percentage policy with largest-remainder accounting."""

    def allocate(
        self,
        request: AllocateContextSectionBudgetsRequest,
    ) -> ContextSectionBudgetAllocation:
        maximum_context_tokens = request.maximum_tokens - request.model_output_reserve_tokens
        base_tokens = tuple(
            maximum_context_tokens * weight // 100
            for _, weight in CANONICAL_CONTEXT_SECTION_WEIGHTS
        )
        remainder_count = maximum_context_tokens - sum(base_tokens)
        remainder_order = sorted(
            range(len(CANONICAL_CONTEXT_SECTION_WEIGHTS)),
            key=lambda index: (
                -(maximum_context_tokens * CANONICAL_CONTEXT_SECTION_WEIGHTS[index][1] % 100),
                index,
            ),
        )
        remainder_indexes = frozenset(remainder_order[:remainder_count])

        section_budgets = tuple(
            ContextSectionBudget(
                section=section,
                weight_percent=weight,
                base_tokens=base_tokens[index],
                remainder_tokens=1 if index in remainder_indexes else 0,
                allocated_tokens=base_tokens[index] + (1 if index in remainder_indexes else 0),
            )
            for index, (section, weight) in enumerate(CANONICAL_CONTEXT_SECTION_WEIGHTS)
        )
        total_allocated_tokens = sum(item.allocated_tokens for item in section_budgets)
        return ContextSectionBudgetAllocation(
            policy_identity=PERCENTAGE_LARGEST_REMAINDER_V1,
            maximum_tokens=request.maximum_tokens,
            model_output_reserve_tokens=request.model_output_reserve_tokens,
            maximum_context_tokens=maximum_context_tokens,
            section_budgets=section_budgets,
            total_allocated_tokens=total_allocated_tokens,
            total_accounted_tokens=(total_allocated_tokens + request.model_output_reserve_tokens),
        )
