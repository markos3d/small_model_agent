from __future__ import annotations

import json
from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregationResult,
    UserPromptOnlyHumanScoreAggregator,
)
from smc.application.compare_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreComparator,
)
from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    UserPromptOnlyHumanScoreAggregation,
)
from smc.domain.user_prompt_only_human_score_comparison import (
    UserPromptOnlyHumanScoreComparison,
    UserPromptOnlyHumanScoreComparisonFailure,
    UserPromptOnlyHumanScoreComparisonFailureReason,
    UserPromptOnlyHumanScoreRatioDifference,
)
from smc.domain.user_prompt_only_trace_set_json import (
    canonical_user_prompt_only_trace_set_json_text,
)
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)
from tests.unit.test_aggregate_user_prompt_only_human_scores import _CompletedSheetLookupFake
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


@dataclass
class _AggregatorFake:
    results: dict[str, UserPromptOnlyHumanScoreAggregationResult]
    run_ids: list[str] = field(default_factory=list)

    def aggregate(self, run_id: str) -> UserPromptOnlyHumanScoreAggregationResult:
        self.run_ids.append(run_id)
        return self.results[run_id]


def _aggregation(
    run_id: str,
    *,
    offset: int = 0,
    alternate_suite: bool = False,
) -> UserPromptOnlyHumanScoreAggregation:
    trace_set = _trace_set(run_id)
    if alternate_suite:
        value = json.loads(canonical_user_prompt_only_trace_set_json_text(trace_set))
        value["source_suite"]["tasks"][0]["prompt"] = "A different benchmark prompt."
        document = (json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
        decoded = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(document)
        assert isinstance(decoded, UserPromptOnlyTraceSetJsonDecodingSuccess)
        trace_set = decoded.trace_set
    completed = _completed_sheet(trace_set, offset=offset)
    found = UserPromptOnlyCompletedHumanScoringSheetFound(
        format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FOUND,
        completed_sheet=completed,
    )
    result = UserPromptOnlyHumanScoreAggregator(  # type: ignore[arg-type]
        _CompletedSheetLookupFake(found)
    ).aggregate(run_id)
    assert isinstance(result, UserPromptOnlyHumanScoreAggregation)
    return result


def _comparator(
    reference: UserPromptOnlyHumanScoreAggregation,
    candidate: UserPromptOnlyHumanScoreAggregation,
) -> tuple[UserPromptOnlyHumanScoreComparator, _AggregatorFake]:
    fake = _AggregatorFake(
        {
            reference.run_id: reference,
            candidate.run_id: candidate,
        }
    )
    return UserPromptOnlyHumanScoreComparator(fake), fake  # type: ignore[arg-type]


def _comparison() -> UserPromptOnlyHumanScoreComparison:
    comparator, _ = _comparator(
        _aggregation("reference-run"),
        _aggregation("candidate-run", offset=1),
    )
    result = comparator.compare("reference-run", "candidate-run")
    assert isinstance(result, UserPromptOnlyHumanScoreComparison)
    return result


def test_comparison_preserves_ordered_sources_and_exact_unreduced_differences() -> None:
    reference = _aggregation("reference-run")
    candidate = _aggregation("candidate-run", offset=1)
    comparator, fake = _comparator(reference, candidate)

    result = comparator.compare("reference-run", "candidate-run")

    assert isinstance(result, UserPromptOnlyHumanScoreComparison)
    assert fake.run_ids == ["reference-run", "candidate-run"]
    assert result.reference_aggregation is reference
    assert result.candidate_aggregation is candidate
    assert result.reference_run_id == "reference-run"
    assert result.candidate_run_id == "candidate-run"
    assert result.suite_id == "phase5-core"
    assert result.task_count == 2
    assert tuple(item.difference.numerator for item in result.rubric_comparisons) == (
        2,
        2,
        2,
        -3,
        -3,
        2,
    )
    assert tuple(item.difference.denominator for item in result.rubric_comparisons) == (
        8,
        8,
        8,
        8,
        8,
        8,
    )
    for index, item in enumerate(result.rubric_comparisons):
        assert item.reference is reference.rubric_aggregations[index]
        assert item.candidate is candidate.rubric_aggregations[index]
    assert result.cross_rubric_comparison.reference is reference.cross_rubric_aggregation
    assert result.cross_rubric_comparison.candidate is candidate.cross_rubric_aggregation
    assert result.cross_rubric_comparison.difference == UserPromptOnlyHumanScoreRatioDifference(
        numerator=2,
        denominator=48,
    )
    assert not {"outcome", "rank", "threshold", "significance"}.intersection(
        UserPromptOnlyHumanScoreComparison.model_fields
    )


def test_swapping_ordered_roles_negates_every_exact_difference() -> None:
    reference = _aggregation("reference-run")
    candidate = _aggregation("candidate-run", offset=1)
    comparator, _ = _comparator(reference, candidate)

    forward = comparator.compare("reference-run", "candidate-run")
    reverse = comparator.compare("candidate-run", "reference-run")

    assert isinstance(forward, UserPromptOnlyHumanScoreComparison)
    assert isinstance(reverse, UserPromptOnlyHumanScoreComparison)
    assert tuple(item.difference.numerator for item in reverse.rubric_comparisons) == tuple(
        -item.difference.numerator for item in forward.rubric_comparisons
    )
    assert reverse.cross_rubric_comparison.difference.numerator == (
        -forward.cross_rubric_comparison.difference.numerator
    )


@pytest.mark.parametrize(
    ("reference_run_id", "candidate_run_id", "reason"),
    [
        (" invalid", "candidate-run", "invalid_reference_run_id"),
        ("reference-run", " invalid", "invalid_candidate_run_id"),
        ("same-run", "same-run", "identical_run_ids"),
    ],
)
def test_run_role_failures_close_before_lookup_in_precedence_order(
    reference_run_id: str,
    candidate_run_id: str,
    reason: str,
) -> None:
    fake = _AggregatorFake({})
    comparator = UserPromptOnlyHumanScoreComparator(fake)  # type: ignore[arg-type]

    result = comparator.compare(reference_run_id, candidate_run_id)

    assert isinstance(result, UserPromptOnlyHumanScoreComparisonFailure)
    assert result.reason is UserPromptOnlyHumanScoreComparisonFailureReason(reason)
    assert fake.run_ids == []
    assert set(result.model_dump()) == {
        "format_identity",
        "outcome",
        "reason",
        "reference_run_id",
        "candidate_run_id",
    }


def test_failure_contract_rejects_a_reason_inconsistent_with_ordered_run_ids() -> None:
    comparator = UserPromptOnlyHumanScoreComparator(_AggregatorFake({}))  # type: ignore[arg-type]
    valid_failure = comparator.compare("same-run", "same-run")
    assert isinstance(valid_failure, UserPromptOnlyHumanScoreComparisonFailure)
    values = valid_failure.model_dump(mode="python")

    with pytest.raises(ValidationError):
        UserPromptOnlyHumanScoreComparisonFailure.model_validate(
            values | {"candidate_run_id": "different-run"}
        )


def test_reference_lookup_failure_passes_through_and_prevents_candidate_lookup() -> None:
    missing = UserPromptOnlyCompletedHumanScoringSheetNotFound(
        format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.NOT_FOUND,
        run_id="reference-run",
    )
    fake = _AggregatorFake(
        {
            "reference-run": missing,
            "candidate-run": _aggregation("candidate-run"),
        }
    )
    comparator = UserPromptOnlyHumanScoreComparator(fake)  # type: ignore[arg-type]

    result = comparator.compare("reference-run", "candidate-run")

    assert result is missing
    assert fake.run_ids == ["reference-run"]


def test_candidate_lookup_failure_passes_through_after_reference_success() -> None:
    missing = UserPromptOnlyCompletedHumanScoringSheetNotFound(
        format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.NOT_FOUND,
        run_id="candidate-run",
    )
    fake = _AggregatorFake(
        {
            "reference-run": _aggregation("reference-run"),
            "candidate-run": missing,
        }
    )
    comparator = UserPromptOnlyHumanScoreComparator(fake)  # type: ignore[arg-type]

    result = comparator.compare("reference-run", "candidate-run")

    assert result is missing
    assert fake.run_ids == ["reference-run", "candidate-run"]


def test_different_complete_source_suites_fail_without_partial_comparison() -> None:
    reference = _aggregation("reference-run")
    candidate = _aggregation("candidate-run", alternate_suite=True)
    comparator, fake = _comparator(reference, candidate)

    result = comparator.compare("reference-run", "candidate-run")

    assert isinstance(result, UserPromptOnlyHumanScoreComparisonFailure)
    assert result.reason is (
        UserPromptOnlyHumanScoreComparisonFailureReason.INCOMPARABLE_SOURCE_SUITE
    )
    assert reference.suite_id == candidate.suite_id == "phase5-core"
    assert fake.run_ids == ["reference-run", "candidate-run"]
    assert "earned_score" not in result.model_dump_json()
    assert "difference" not in result.model_dump_json()


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("reference_run_id", "candidate-run"),
        ("rubric_comparisons", None),
        ("cross_rubric_comparison", None),
    ],
)
def test_comparison_rejects_role_order_and_inconsistent_derived_evidence(
    field: str,
    replacement: object,
) -> None:
    comparison = _comparison()
    if field == "rubric_comparisons":
        replacement = tuple(reversed(comparison.rubric_comparisons))
    elif field == "cross_rubric_comparison":
        replacement = comparison.cross_rubric_comparison.model_copy(
            update={
                "difference": UserPromptOnlyHumanScoreRatioDifference(
                    numerator=0,
                    denominator=48,
                )
            }
        )
    values = comparison.model_dump(mode="python")
    values["reference_aggregation"] = comparison.reference_aggregation
    values["candidate_aggregation"] = comparison.candidate_aggregation
    values[field] = replacement

    with pytest.raises(ValidationError):
        UserPromptOnlyHumanScoreComparison.model_validate(values)
