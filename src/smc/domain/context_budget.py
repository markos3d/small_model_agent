from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContextSectionIdentity(StrEnum):
    """Canonical identities and order for the initial context packet sections."""

    TASK = "task"
    MANDATORY_RULES = "mandatory_rules"
    ARCHITECTURE = "architecture"
    PATTERNS = "patterns"
    REPOSITORY_EVIDENCE = "repository_evidence"
    WARNINGS = "warnings"
    OUTPUT_CONTRACT = "output_contract"


CANONICAL_CONTEXT_SECTION_WEIGHTS: tuple[tuple[ContextSectionIdentity, int], ...] = (
    (ContextSectionIdentity.TASK, 3),
    (ContextSectionIdentity.MANDATORY_RULES, 15),
    (ContextSectionIdentity.ARCHITECTURE, 10),
    (ContextSectionIdentity.PATTERNS, 25),
    (ContextSectionIdentity.REPOSITORY_EVIDENCE, 37),
    (ContextSectionIdentity.WARNINGS, 5),
    (ContextSectionIdentity.OUTPUT_CONTRACT, 5),
)


class ContextSectionBudgetPolicyIdentity(BaseModel):
    """Stable name and version of one deterministic section-allocation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


PERCENTAGE_LARGEST_REMAINDER_V1 = ContextSectionBudgetPolicyIdentity(
    name="percentage_largest_remainder",
    version=1,
)


class ContextSectionBudget(BaseModel):
    """Exact allocation evidence for one canonical context section."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    section: ContextSectionIdentity
    weight_percent: int = Field(gt=0, le=100, strict=True)
    base_tokens: int = Field(ge=0, strict=True)
    remainder_tokens: int = Field(ge=0, le=1, strict=True)
    allocated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_allocation(self) -> ContextSectionBudget:
        if self.allocated_tokens != self.base_tokens + self.remainder_tokens:
            raise ValueError("section allocation must equal base plus remainder tokens")
        return self


class ContextSectionBudgetAllocation(BaseModel):
    """Closed, immutable accounting for a full model window and its section budgets."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    policy_identity: ContextSectionBudgetPolicyIdentity
    maximum_tokens: int = Field(gt=0, strict=True)
    model_output_reserve_tokens: int = Field(ge=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    section_budgets: tuple[ContextSectionBudget, ...]
    total_allocated_tokens: int = Field(gt=0, strict=True)
    total_accounted_tokens: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_budget_allocation(self) -> ContextSectionBudgetAllocation:
        if self.policy_identity != PERCENTAGE_LARGEST_REMAINDER_V1:
            raise ValueError("section budget allocation requires the supported policy identity")
        if self.model_output_reserve_tokens >= self.maximum_tokens:
            raise ValueError("model output reserve must be smaller than maximum tokens")

        expected_context_tokens = self.maximum_tokens - self.model_output_reserve_tokens
        if self.maximum_context_tokens != expected_context_tokens:
            raise ValueError("maximum context tokens must equal maximum minus model output reserve")

        expected_sections = tuple(section for section, _ in CANONICAL_CONTEXT_SECTION_WEIGHTS)
        expected_weights = tuple(weight for _, weight in CANONICAL_CONTEXT_SECTION_WEIGHTS)
        if tuple(item.section for item in self.section_budgets) != expected_sections:
            raise ValueError(
                "section budgets must use every canonical section exactly once in order"
            )
        if tuple(item.weight_percent for item in self.section_budgets) != expected_weights:
            raise ValueError("section budgets must preserve the versioned policy weights")

        expected_bases = tuple(
            expected_context_tokens * weight // 100 for weight in expected_weights
        )
        if tuple(item.base_tokens for item in self.section_budgets) != expected_bases:
            raise ValueError("section base tokens must equal exact percentage floors")

        remainder_count = expected_context_tokens - sum(expected_bases)
        remainder_order = sorted(
            range(len(expected_weights)),
            key=lambda index: (
                -(expected_context_tokens * expected_weights[index] % 100),
                index,
            ),
        )
        remainder_indexes = frozenset(remainder_order[:remainder_count])
        expected_remainders = tuple(
            1 if index in remainder_indexes else 0 for index in range(len(expected_weights))
        )
        if tuple(item.remainder_tokens for item in self.section_budgets) != expected_remainders:
            raise ValueError(
                "section remainder tokens must follow largest remainder and canonical tie order"
            )

        allocated_sum = sum(item.allocated_tokens for item in self.section_budgets)
        if self.total_allocated_tokens != allocated_sum:
            raise ValueError("total allocated tokens must equal the exact section allocation sum")
        if allocated_sum != expected_context_tokens:
            raise ValueError("section allocations must account for every context token")
        if self.total_accounted_tokens != (
            self.total_allocated_tokens + self.model_output_reserve_tokens
        ):
            raise ValueError("total accounted tokens must equal allocation plus output reserve")
        if self.total_accounted_tokens != self.maximum_tokens:
            raise ValueError("total accounted tokens must equal maximum tokens")
        return self
