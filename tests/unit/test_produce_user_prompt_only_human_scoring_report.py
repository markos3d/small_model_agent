from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.produce_user_prompt_only_human_scoring_report import (
    UserPromptOnlyHumanScoringReportProducer,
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
from smc.domain.user_prompt_only_human_scoring_report import (
    UserPromptOnlyHumanScoringReport,
    UserPromptOnlyHumanScoringReportFailure,
    UserPromptOnlyHumanScoringReportFailureReason,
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


def test_report_preserves_authoritative_sheet_task_order_and_score_records() -> None:
    found = _found_result()
    storage = _CompletedSheetLookupFake(found)

    result = UserPromptOnlyHumanScoringReportProducer(storage).produce("suite-run-001")  # type: ignore[arg-type]

    assert isinstance(result, UserPromptOnlyHumanScoringReport)
    assert storage.run_ids == ["suite-run-001"]
    assert result.source_completed_sheet is found.completed_sheet
    assert result.run_id == "suite-run-001"
    assert result.suite_id == "phase5-core"
    assert result.baseline_identity == "user_prompt_only"
    assert result.model_checkpoint == QWEN38_27B_NVFP4_CHECKPOINT
    assert [item.task_id for item in result.task_scores] == [
        "customer-filtering",
        "invoice-query",
    ]
    assert [item.category.value for item in result.task_scores] == [
        "cross_stack_feature",
        "repository_query",
    ]
    assert all(
        item.source_task_scores is source
        for item, source in zip(
            result.task_scores,
            found.completed_sheet.task_scores,
            strict=True,
        )
    )
    assert not {
        "total",
        "average",
        "ratio",
        "percentage",
        "threshold",
        "pass_fail",
    }.intersection(UserPromptOnlyHumanScoringReport.model_fields)


def test_invalid_run_id_fails_before_lookup_with_sanitized_evidence() -> None:
    storage = _CompletedSheetLookupFake(_found_result())

    result = UserPromptOnlyHumanScoringReportProducer(storage).produce(" invalid")  # type: ignore[arg-type]

    assert isinstance(result, UserPromptOnlyHumanScoringReportFailure)
    assert result.reason is UserPromptOnlyHumanScoringReportFailureReason.INVALID_RUN_ID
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

    result = UserPromptOnlyHumanScoringReportProducer(storage).produce("suite-run-001")  # type: ignore[arg-type]

    assert result is source
    assert storage.run_ids == ["suite-run-001"]


def test_report_rejects_reordered_or_reconstructed_source_score_evidence() -> None:
    found = _found_result()
    report = UserPromptOnlyHumanScoringReportProducer(
        _CompletedSheetLookupFake(found)  # type: ignore[arg-type]
    ).produce("suite-run-001")
    assert isinstance(report, UserPromptOnlyHumanScoringReport)

    with pytest.raises(ValidationError):
        UserPromptOnlyHumanScoringReport.model_validate(
            report.model_copy(update={"task_scores": tuple(reversed(report.task_scores))})
        )
