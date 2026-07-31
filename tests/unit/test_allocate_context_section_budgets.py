import pytest
from pydantic import ValidationError

from smc.application.allocate_context_section_budgets import (
    AllocateContextSectionBudgetsRequest,
    DeterministicContextSectionBudgetAllocator,
)
from smc.domain.context_budget import (
    PERCENTAGE_LARGEST_REMAINDER_V1,
    ContextSectionBudgetAllocation,
    ContextSectionBudgetPolicyIdentity,
    ContextSectionIdentity,
)


def _allocate(
    maximum_tokens: int = 10_000,
    model_output_reserve_tokens: int = 3_000,
) -> ContextSectionBudgetAllocation:
    return DeterministicContextSectionBudgetAllocator().allocate(
        AllocateContextSectionBudgetsRequest(
            maximum_tokens=maximum_tokens,
            model_output_reserve_tokens=model_output_reserve_tokens,
        )
    )


def test_allocator_derives_context_maximum_and_exact_default_section_totals() -> None:
    result = _allocate()

    assert result.policy_identity == PERCENTAGE_LARGEST_REMAINDER_V1
    assert result.maximum_tokens == 10_000
    assert result.model_output_reserve_tokens == 3_000
    assert result.maximum_context_tokens == 7_000
    assert tuple(item.section for item in result.section_budgets) == tuple(ContextSectionIdentity)
    assert tuple(item.weight_percent for item in result.section_budgets) == (
        3,
        15,
        10,
        25,
        37,
        5,
        5,
    )
    assert tuple(item.allocated_tokens for item in result.section_budgets) == (
        210,
        1_050,
        700,
        1_750,
        2_590,
        350,
        350,
    )
    assert result.total_allocated_tokens == 7_000
    assert result.total_accounted_tokens == 10_000


def test_largest_fractional_remainder_wins_before_canonical_tie_breaking() -> None:
    result = _allocate(maximum_tokens=113, model_output_reserve_tokens=12)

    assert result.maximum_context_tokens == 101
    assert tuple(item.base_tokens for item in result.section_budgets) == (
        3,
        15,
        10,
        25,
        37,
        5,
        5,
    )
    assert tuple(item.remainder_tokens for item in result.section_budgets) == (
        0,
        0,
        0,
        0,
        1,
        0,
        0,
    )
    assert result.total_allocated_tokens == 101
    assert result.total_accounted_tokens == 113


def test_equal_fractional_remainders_use_canonical_section_order() -> None:
    result = _allocate(maximum_tokens=10, model_output_reserve_tokens=0)

    assert tuple(item.section for item in result.section_budgets if item.remainder_tokens) == (
        ContextSectionIdentity.MANDATORY_RULES,
        ContextSectionIdentity.PATTERNS,
        ContextSectionIdentity.REPOSITORY_EVIDENCE,
    )
    assert result.total_allocated_tokens == 10


@pytest.mark.parametrize(
    ("maximum_tokens", "reserve"),
    (
        (True, 0),
        (10.0, 0),
        (0, 0),
        (10, True),
        (10, 1.0),
        (10, -1),
        (10, 10),
        (10, 11),
    ),
)
def test_request_rejects_non_integer_or_inconsistent_budget_inputs(
    maximum_tokens: object,
    reserve: object,
) -> None:
    with pytest.raises(ValidationError):
        AllocateContextSectionBudgetsRequest.model_validate(
            {
                "maximum_tokens": maximum_tokens,
                "model_output_reserve_tokens": reserve,
            }
        )


def test_allocation_is_immutable_and_rejects_unknown_evidence() -> None:
    result = _allocate()

    with pytest.raises(ValidationError):
        ContextSectionBudgetAllocation.model_validate(
            {**result.model_dump(), "unexpected": "evidence"}
        )
    with pytest.raises(ValidationError):
        result.maximum_tokens = 20_000  # type: ignore[misc]


@pytest.mark.parametrize(
    ("field", "value", "message"),
    (
        ("maximum_context_tokens", 6_999, "maximum context tokens"),
        ("total_allocated_tokens", 6_999, "total allocated tokens"),
        ("total_accounted_tokens", 9_999, "total accounted tokens"),
    ),
)
def test_allocation_rejects_inconsistent_total_evidence(
    field: str,
    value: int,
    message: str,
) -> None:
    evidence = _allocate().model_dump()
    evidence[field] = value

    with pytest.raises(ValidationError, match=message):
        ContextSectionBudgetAllocation.model_validate(evidence)


def test_allocation_rejects_inconsistent_section_identity_weight_and_remainder() -> None:
    evidence = _allocate(maximum_tokens=113, model_output_reserve_tokens=12).model_dump()

    wrong_identity = evidence.copy()
    wrong_identity["section_budgets"] = [item.copy() for item in evidence["section_budgets"]]
    wrong_identity["section_budgets"][0]["section"] = "warnings"
    with pytest.raises(ValidationError, match="canonical section"):
        ContextSectionBudgetAllocation.model_validate(wrong_identity)

    wrong_weight = evidence.copy()
    wrong_weight["section_budgets"] = [item.copy() for item in evidence["section_budgets"]]
    wrong_weight["section_budgets"][0]["weight_percent"] = 4
    with pytest.raises(ValidationError, match="policy weights"):
        ContextSectionBudgetAllocation.model_validate(wrong_weight)

    wrong_remainder = evidence.copy()
    wrong_remainder["section_budgets"] = [item.copy() for item in evidence["section_budgets"]]
    wrong_remainder["section_budgets"][4]["remainder_tokens"] = 0
    wrong_remainder["section_budgets"][4]["allocated_tokens"] = 37
    with pytest.raises(ValidationError, match="remainder tokens"):
        ContextSectionBudgetAllocation.model_validate(wrong_remainder)


def test_allocation_rejects_an_unsupported_policy_identity() -> None:
    evidence = _allocate().model_dump()
    evidence["policy_identity"] = ContextSectionBudgetPolicyIdentity(
        name="percentage_largest_remainder",
        version=2,
    ).model_dump()

    with pytest.raises(ValidationError, match="supported policy identity"):
        ContextSectionBudgetAllocation.model_validate(evidence)
