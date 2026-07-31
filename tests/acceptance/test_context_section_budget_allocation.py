import json
from pathlib import Path

from smc.application.allocate_context_section_budgets import (
    AllocateContextSectionBudgetsRequest,
    DeterministicContextSectionBudgetAllocator,
)
from smc.domain.context_budget import PERCENTAGE_LARGEST_REMAINDER_V1

EXPECTED = (
    Path(__file__).parents[1]
    / "fixtures"
    / "expected"
    / "phase4-context-section-budget-allocation-v1.json"
)


def test_versioned_context_section_budget_allocation_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))

    assert expected["schema_version"] == 1
    assert expected["policy_identity"] == PERCENTAGE_LARGEST_REMAINDER_V1.model_dump(mode="json")
    results = {
        case["name"]: DeterministicContextSectionBudgetAllocator()
        .allocate(
            AllocateContextSectionBudgetsRequest(
                maximum_tokens=case["maximum_tokens"],
                model_output_reserve_tokens=case["model_output_reserve_tokens"],
            )
        )
        .model_dump(mode="json")
        for case in expected["cases"]
    }

    assert results == expected["results"]
