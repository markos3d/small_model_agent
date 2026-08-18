from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregator,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    GetUserPromptOnlyCompletedHumanScoringSheetRequest,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER,
    UserPromptOnlyHumanScoreAggregation,
    UserPromptOnlyHumanScoreAggregationFailure,
    UserPromptOnlyHumanScoreAggregationFailureReason,
)
from smc.domain.user_prompt_only_run_specification import QWEN38_27B_NVFP4_CHECKPOINT
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


@dataclass
class _CompletedSheetLookupFake:
    result: object
    run_ids: list[str] = field(default_factory=list)

    def get(self, request: GetUserPromptOnlyCompletedHumanScoringSheetRequest) -> object:
        self.run_ids.append(request.run_id)
        return self.result


def _found_result() -> UserPromptOnlyCompletedHumanScoringSheetFound:
    completed = _completed_sheet(_trace_set())
    return UserPromptOnlyCompletedHumanScoringSheetFound(
        format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FOUND,
        completed_sheet=completed,
    )


def _aggregation() -> UserPromptOnlyHumanScoreAggregation:
    result = UserPromptOnlyHumanScoreAggregator(  # type: ignore[arg-type]
        _CompletedSheetLookupFake(_found_result())
    ).aggregate("suite-run-001")
    assert isinstance(result, UserPromptOnlyHumanScoreAggregation)
    return result


def test_aggregation_uses_exact_unreduced_task_count_denominators() -> None:
    found = _found_result()
    storage = _CompletedSheetLookupFake(found)

    result = UserPromptOnlyHumanScoreAggregator(storage).aggregate("suite-run-001")  # type: ignore[arg-type]

    assert isinstance(result, UserPromptOnlyHumanScoreAggregation)
    assert storage.run_ids == ["suite-run-001"]
    assert result.source_completed_sheet is found.completed_sheet
    assert result.run_id == "suite-run-001"
    assert result.suite_id == "phase5-core"
    assert result.baseline_identity == "user_prompt_only"
    assert result.model_checkpoint == QWEN38_27B_NVFP4_CHECKPOINT
    assert result.task_count == 2
    assert tuple(item.rubric for item in result.rubric_aggregations) == (
        CANONICAL_USER_PROMPT_ONLY_HUMAN_RUBRIC_ORDER
    )
    assert tuple(
        (item.earned_score, item.possible_score) for item in result.rubric_aggregations
    ) == ((1, 8), (3, 8), (5, 8), (7, 8), (4, 8), (1, 8))
    assert (
        result.cross_rubric_aggregation.earned_score,
        result.cross_rubric_aggregation.possible_score,
    ) == (21, 48)
    assert not {"average", "percentage", "threshold", "pass_fail"}.intersection(
        UserPromptOnlyHumanScoreAggregation.model_fields
    )


def test_invalid_run_id_fails_before_lookup_with_sanitized_evidence() -> None:
    storage = _CompletedSheetLookupFake(_found_result())

    result = UserPromptOnlyHumanScoreAggregator(storage).aggregate(" invalid")  # type: ignore[arg-type]

    assert isinstance(result, UserPromptOnlyHumanScoreAggregationFailure)
    assert result.reason is UserPromptOnlyHumanScoreAggregationFailureReason.INVALID_RUN_ID
    assert storage.run_ids == []
    assert set(result.model_dump()) == {"format_identity", "outcome", "reason", "run_id"}


@pytest.mark.parametrize("reason", [None, "storage_unavailable", "invalid_stored_evidence"])
def test_lookup_failures_pass_through_unchanged(reason: str | None) -> None:
    if reason is None:
        source = UserPromptOnlyCompletedHumanScoringSheetNotFound(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.NOT_FOUND,
            run_id="suite-run-001",
        )
    else:
        source = UserPromptOnlyCompletedHumanScoringSheetStorageFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FAILED,
            run_id="suite-run-001",
            reason=UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason(reason),
        )
    storage = _CompletedSheetLookupFake(source)

    result = UserPromptOnlyHumanScoreAggregator(storage).aggregate("suite-run-001")  # type: ignore[arg-type]

    assert result is source
    assert storage.run_ids == ["suite-run-001"]


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("task_count", 1),
        ("rubric_aggregations", None),
        ("cross_rubric_aggregation", {"earned_score": 21, "possible_score": 24}),
    ],
)
def test_aggregation_rejects_inconsistent_derived_evidence(
    field: str,
    replacement: object,
) -> None:
    aggregation = _aggregation()
    if field == "rubric_aggregations":
        replacement = tuple(reversed(aggregation.rubric_aggregations))
    values = aggregation.model_dump(mode="python")
    values["source_completed_sheet"] = aggregation.source_completed_sheet
    values[field] = replacement

    with pytest.raises(ValidationError):
        UserPromptOnlyHumanScoreAggregation.model_validate(values)
