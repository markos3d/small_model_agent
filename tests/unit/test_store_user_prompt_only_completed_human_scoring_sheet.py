from __future__ import annotations

import json
from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.ports.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    GetUserPromptOnlyCompletedHumanScoringSheetRequest,
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
)
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from tests.unit.test_store_user_prompt_only_trace_set import _TraceSetStorageFake
from tests.unit.test_user_prompt_only_trace_set import _trace_set


@dataclass
class _CompletedSheetStorageFake:
    values: dict[str, bytes] = field(default_factory=dict)
    fail_create: bool = False
    fail_get: bool = False
    invalid_create: bool = False
    invalid_get: bool = False

    def create(self, run_id: str, document_bytes: bytes) -> bytes | None:
        if self.invalid_create:
            raise UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError()
        if self.fail_create:
            raise RuntimeError("secret completed-sheet create failure")
        existing = self.values.get(run_id)
        if existing is None:
            self.values[run_id] = document_bytes
        return existing

    def get(self, run_id: str) -> bytes | None:
        if self.invalid_get:
            raise UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError()
        if self.fail_get:
            raise RuntimeError("secret completed-sheet read failure")
        return self.values.get(run_id)


def _completed_sheet(
    trace_set: UserPromptOnlyTraceSet,
    *,
    offset: int = 0,
) -> UserPromptOnlyCompletedHumanScoringSheet:
    value = json.loads(canonical_user_prompt_only_human_scoring_sheet_json_text(trace_set))
    for item_index, item in enumerate(value["task_scoring_items"]):
        for score_index, score_name in enumerate(item["scores"]):
            item["scores"][score_name] = (offset + item_index + score_index) % 5
    document_bytes = (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode("utf-8")
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        _TraceSetStorageFake(values={trace_set.run_id: trace_set})
    )
    result = UserPromptOnlyHumanScoringSheetIngestor(trace_storage).ingest(document_bytes)
    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheet)
    return result


def _coordinator(
    raw_storage: _CompletedSheetStorageFake,
    trace_set: UserPromptOnlyTraceSet,
    *,
    trace_values: bool = True,
    trace_failure: bool = False,
) -> UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator:
    trace_storage = _TraceSetStorageFake(
        values={trace_set.run_id: trace_set} if trace_values else {},
        fail_get=trace_failure,
    )
    return UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        raw_storage,
        UserPromptOnlyTraceSetStorageCoordinator(trace_storage),
    )


def test_store_and_get_preserve_exact_bytes_and_accepted_evidence() -> None:
    trace_set = _trace_set()
    supplied = _completed_sheet(trace_set)
    raw_storage = _CompletedSheetStorageFake()
    coordinator = _coordinator(raw_storage, trace_set)

    stored = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=supplied)
    )
    found = coordinator.get(
        GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id)
    )

    assert isinstance(stored, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert stored.completed_sheet is supplied
    assert raw_storage.values[trace_set.run_id] is supplied.document_bytes
    assert isinstance(found, UserPromptOnlyCompletedHumanScoringSheetFound)
    assert found.completed_sheet.document_bytes == supplied.document_bytes
    assert found.completed_sheet.source_trace_set is trace_set
    assert found.completed_sheet.task_scores == supplied.task_scores


def test_exact_bytes_are_idempotent_and_different_scores_conflict_without_replacement() -> None:
    trace_set = _trace_set()
    first = _completed_sheet(trace_set)
    repeated = _completed_sheet(trace_set)
    conflicting = _completed_sheet(trace_set, offset=1)
    raw_storage = _CompletedSheetStorageFake()
    coordinator = _coordinator(raw_storage, trace_set)
    assert isinstance(
        coordinator.store(
            StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=first)
        ),
        UserPromptOnlyCompletedHumanScoringSheetStored,
    )

    repeated_result = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=repeated)
    )
    conflict_result = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=conflicting)
    )

    assert isinstance(repeated_result, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert repeated_result.completed_sheet is repeated
    assert isinstance(conflict_result, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert (
        conflict_result.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.ALREADY_EXISTS
    )
    assert raw_storage.values[trace_set.run_id] == first.document_bytes


def test_missing_authoritative_trace_rejects_supplied_sheet_before_write() -> None:
    trace_set = _trace_set()
    raw_storage = _CompletedSheetStorageFake()
    coordinator = _coordinator(raw_storage, trace_set, trace_values=False)

    result = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(
            completed_sheet=_completed_sheet(trace_set)
        )
    )

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert (
        result.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_SOURCE_EVIDENCE
    )
    assert raw_storage.values == {}


def test_absence_corruption_and_stored_run_mismatch_fail_closed() -> None:
    trace_set = _trace_set()
    foreign_trace = _trace_set("foreign-run")
    raw_storage = _CompletedSheetStorageFake()
    trace_storage = _TraceSetStorageFake(
        values={trace_set.run_id: trace_set, foreign_trace.run_id: foreign_trace}
    )
    coordinator = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        raw_storage,
        UserPromptOnlyTraceSetStorageCoordinator(trace_storage),
    )

    missing = coordinator.get(
        GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id)
    )
    raw_storage.values[trace_set.run_id] = b"not canonical review evidence\n"
    corrupt = coordinator.get(
        GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id)
    )
    raw_storage.values[trace_set.run_id] = _completed_sheet(foreign_trace).document_bytes
    mismatch = coordinator.get(
        GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id)
    )

    assert isinstance(missing, UserPromptOnlyCompletedHumanScoringSheetNotFound)
    assert isinstance(corrupt, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert isinstance(mismatch, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert corrupt.reason is mismatch.reason
    assert (
        corrupt.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE
    )


def test_operational_and_marker_failures_are_sanitized() -> None:
    trace_set = _trace_set()
    supplied = _completed_sheet(trace_set)
    raw_storage = _CompletedSheetStorageFake(fail_create=True, fail_get=True)
    coordinator = _coordinator(raw_storage, trace_set)

    create_failure = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=supplied)
    )
    get_failure = coordinator.get(
        GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=trace_set.run_id)
    )
    raw_storage.fail_create = False
    raw_storage.fail_get = False
    raw_storage.invalid_create = True
    marker_failure = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=supplied)
    )

    assert isinstance(create_failure, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert isinstance(get_failure, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert create_failure.reason is get_failure.reason
    assert (
        create_failure.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE
    )
    assert isinstance(marker_failure, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert (
        marker_failure.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE
    )
    for failure in (create_failure, get_failure, marker_failure):
        dumped = failure.model_dump_json()
        assert set(failure.model_dump()) == {"format_identity", "outcome", "run_id", "reason"}
        assert "secret" not in dumped
        assert "scores" not in dumped


def test_trace_storage_unavailability_remains_storage_unavailable_before_write() -> None:
    trace_set = _trace_set()
    raw_storage = _CompletedSheetStorageFake()
    coordinator = _coordinator(raw_storage, trace_set, trace_failure=True)

    result = coordinator.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(
            completed_sheet=_completed_sheet(trace_set)
        )
    )

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert (
        result.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE
    )
    assert raw_storage.values == {}


def test_invalid_stored_evidence_marker_is_closed_and_argument_free() -> None:
    marker = UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError()

    assert marker.args == ()
    assert str(marker) == ""
    with pytest.raises(TypeError):
        UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError(  # type: ignore[call-arg]
            "stored detail"
        )


def test_success_result_revalidates_completed_sheet_invariants() -> None:
    completed = _completed_sheet(_trace_set())
    invalid = completed.model_copy(update={"document_bytes": b"changed\n"})

    with pytest.raises(ValidationError):
        UserPromptOnlyCompletedHumanScoringSheetStored(
            format_identity=(CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1),
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.STORED,
            completed_sheet=invalid,
        )
