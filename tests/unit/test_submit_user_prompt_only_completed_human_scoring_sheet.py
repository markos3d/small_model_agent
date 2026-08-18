from pathlib import Path

from smc.application.decode_user_prompt_only_human_scoring_sheet_json import (
    DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder,
)
from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.application.submit_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
    _CompletedSheetStorageFake,
)
from tests.unit.test_store_user_prompt_only_trace_set import _TraceSetStorageFake
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _loaded(document_bytes: bytes) -> UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess:
    return UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess(
        loader_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.SUCCEEDED,
        source_path=Path.cwd() / "review/completed.json",
        maximum_size_bytes=(
            CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
        ),
        decoding_result=DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder().decode(
            document_bytes
        ),
    )


def _submission(
    raw_storage: _CompletedSheetStorageFake,
    trace_storage: _TraceSetStorageFake,
) -> UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator:
    traces = UserPromptOnlyTraceSetStorageCoordinator(trace_storage)
    return UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator(
        UserPromptOnlyHumanScoringSheetIngestor(traces),
        UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(raw_storage, traces),
    )


def test_submits_exact_bytes_idempotently_and_reports_immutable_conflict() -> None:
    trace_set = _trace_set()
    raw_storage = _CompletedSheetStorageFake()
    submission = _submission(
        raw_storage,
        _TraceSetStorageFake(values={trace_set.run_id: trace_set}),
    )
    first = _completed_sheet(trace_set)
    conflict = _completed_sheet(trace_set, offset=1)

    stored = submission.submit(_loaded(first.document_bytes))
    repeated = submission.submit(_loaded(first.document_bytes))
    conflicted = submission.submit(_loaded(conflict.document_bytes))

    assert isinstance(stored, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert stored.completed_sheet.document_bytes == first.document_bytes
    assert isinstance(repeated, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert isinstance(conflicted, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert (
        conflicted.reason
        is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.ALREADY_EXISTS
    )
    assert raw_storage.values[trace_set.run_id] == first.document_bytes


def test_passes_loader_and_decoder_failures_through_without_storage_access() -> None:
    source_path = Path.cwd() / "review/completed.json"
    loader_failure = UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure(
        loader_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.FAILED,
        reason=UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.MISSING_FILE,
        source_path=source_path,
        maximum_size_bytes=(
            CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
        ),
    )
    submission = _submission(
        _CompletedSheetStorageFake(fail_create=True),
        _TraceSetStorageFake(fail_get=True),
    )

    loaded_decoder_failure = _loaded(b"not canonical\n")
    unchanged_loader = submission.submit(loader_failure)
    unchanged_decoder = submission.submit(loaded_decoder_failure)

    assert unchanged_loader is loader_failure
    assert isinstance(unchanged_decoder, UserPromptOnlyHumanScoringSheetJsonDecodingFailure)
    assert unchanged_decoder is loaded_decoder_failure.decoding_result
