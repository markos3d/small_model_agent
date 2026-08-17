from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
    UserPromptOnlyHumanScoringSheetIngestionFailure,
    UserPromptOnlyHumanScoringSheetIngestionFailureReason,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)
from tests.unit.test_store_user_prompt_only_trace_set import _TraceSetStorageFake
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _sheet_bytes(
    mutate: Callable[[dict[str, Any]], None] | None = None,
    *,
    completed: bool = True,
) -> bytes:
    value = json.loads(canonical_user_prompt_only_human_scoring_sheet_json_text(_trace_set()))
    if completed:
        for item_index, item in enumerate(value["task_scoring_items"]):
            for score_index, score_name in enumerate(item["scores"]):
                item["scores"][score_name] = (item_index + score_index) % 5
    if mutate is not None:
        mutate(value)
    return (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode("utf-8")


def _ingestor(
    *, values: bool = True, fail_get: bool = False
) -> UserPromptOnlyHumanScoringSheetIngestor:
    trace_set = _trace_set()
    storage_values = {trace_set.run_id: trace_set} if values else {}
    return UserPromptOnlyHumanScoringSheetIngestor(
        UserPromptOnlyTraceSetStorageCoordinator(
            _TraceSetStorageFake(values=storage_values, fail_get=fail_get)
        )
    )


def test_accepts_only_complete_scores_and_preserves_bytes_and_stored_trace_identity() -> None:
    trace_set = _trace_set()
    storage = _TraceSetStorageFake(values={trace_set.run_id: trace_set})
    ingestor = UserPromptOnlyHumanScoringSheetIngestor(
        UserPromptOnlyTraceSetStorageCoordinator(storage)
    )
    document_bytes = _sheet_bytes()

    result = ingestor.ingest(document_bytes)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheet)
    assert result.document_bytes is document_bytes
    assert result.source_trace_set is trace_set
    assert tuple(item.task_id for item in result.task_scores) == tuple(
        trace.task_id for trace in trace_set.traces
    )
    assert all(
        type(score) is int
        for item in result.task_scores
        for score in item.scores.model_dump().values()
    )


def test_rejects_null_as_incomplete_after_source_verification() -> None:
    result = _ingestor().ingest(_sheet_bytes(completed=False))

    assert isinstance(result, UserPromptOnlyHumanScoringSheetIngestionFailure)
    assert result.reason is UserPromptOnlyHumanScoringSheetIngestionFailureReason.INCOMPLETE_SCORES


@pytest.mark.parametrize(
    ("mutate", "reason"),
    (
        (
            lambda value: value["task_scoring_items"][0]["trace_identity"].update(
                run_id="foreign-run"
            ),
            UserPromptOnlyHumanScoringSheetIngestionFailureReason.FOREIGN_TASK_BINDING,
        ),
        (
            lambda value: value["task_scoring_items"][0]["trace_identity"].update(
                task_id="foreign-task"
            ),
            UserPromptOnlyHumanScoringSheetIngestionFailureReason.FOREIGN_TASK_BINDING,
        ),
        (
            lambda value: value["task_scoring_items"][1]["trace_identity"].update(
                task_id=value["task_scoring_items"][0]["trace_identity"]["task_id"]
            ),
            UserPromptOnlyHumanScoringSheetIngestionFailureReason.DUPLICATE_TASK_BINDING,
        ),
        (
            lambda value: value["task_scoring_items"].pop(),
            UserPromptOnlyHumanScoringSheetIngestionFailureReason.MISSING_TASK_BINDING,
        ),
        (
            lambda value: value["task_scoring_items"].clear(),
            UserPromptOnlyHumanScoringSheetIngestionFailureReason.MISSING_TASK_BINDING,
        ),
        (
            lambda value: value["task_scoring_items"].reverse(),
            UserPromptOnlyHumanScoringSheetIngestionFailureReason.REORDERED_TASK_BINDING,
        ),
    ),
)
def test_rejects_foreign_duplicate_missing_and_reordered_bindings_in_fixed_precedence(
    mutate: Callable[[dict[str, Any]], None],
    reason: UserPromptOnlyHumanScoringSheetIngestionFailureReason,
) -> None:
    result = _ingestor().ingest(_sheet_bytes(mutate))

    assert isinstance(result, UserPromptOnlyHumanScoringSheetIngestionFailure)
    assert result.reason is reason
    assert set(result.model_dump()) == {"format_identity", "outcome", "reason", "run_id"}


@pytest.mark.parametrize(
    "mutate",
    (
        lambda value: value.update(suite_id="other-suite"),
        lambda value: value["model_checkpoint"].update(revision="0" * 40),
        lambda value: value["task_scoring_items"][0]["task"].update(prompt="changed"),
        lambda value: value["task_scoring_items"][0]["invocation_result"].update(
            output_text="changed"
        ),
    ),
)
def test_rejects_every_non_score_edit_against_the_stored_projection(
    mutate: Callable[[dict[str, Any]], None],
) -> None:
    result = _ingestor().ingest(_sheet_bytes(mutate))

    assert isinstance(result, UserPromptOnlyHumanScoringSheetIngestionFailure)
    assert (
        result.reason
        is UserPromptOnlyHumanScoringSheetIngestionFailureReason.SOURCE_EVIDENCE_MISMATCH
    )


def test_passes_lookup_absence_and_storage_failure_through_unchanged() -> None:
    missing = _ingestor(values=False).ingest(_sheet_bytes())
    unavailable = _ingestor(fail_get=True).ingest(_sheet_bytes())

    assert isinstance(missing, UserPromptOnlyTraceSetNotFound)
    assert missing.run_id == "suite-run-001"
    assert isinstance(unavailable, UserPromptOnlyTraceStorageFailure)
    assert unavailable.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE


def test_decoding_failure_returns_without_storage_access() -> None:
    result = _ingestor(fail_get=True).ingest(b"not-json")

    assert isinstance(result, UserPromptOnlyHumanScoringSheetJsonDecodingFailure)
