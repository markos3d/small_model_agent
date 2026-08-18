"""Submit one loaded completed human scoring sheet through accepted seams."""

from __future__ import annotations

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetStoreResult,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
    UserPromptOnlyHumanScoringSheetIngestionFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceStorageFailure,
)

type UserPromptOnlyCompletedHumanScoringSheetSubmissionResult = (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure
    | UserPromptOnlyHumanScoringSheetJsonDecodingFailure
    | UserPromptOnlyHumanScoringSheetIngestionFailure
    | UserPromptOnlyTraceSetNotFound
    | UserPromptOnlyTraceStorageFailure
    | UserPromptOnlyCompletedHumanScoringSheetStoreResult
)


class UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator:
    """Sequence loading evidence, ingestion, and immutable persistence."""

    def __init__(
        self,
        ingestor: UserPromptOnlyHumanScoringSheetIngestor,
        storage: UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
    ) -> None:
        self._ingestor = ingestor
        self._storage = storage

    def submit(
        self,
        load_result: UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult,
    ) -> UserPromptOnlyCompletedHumanScoringSheetSubmissionResult:
        if not isinstance(load_result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess):
            return load_result
        decoded = load_result.decoding_result
        if isinstance(decoded, UserPromptOnlyHumanScoringSheetJsonDecodingFailure):
            return decoded
        if not isinstance(decoded, UserPromptOnlyHumanScoringSheetJsonDecodingSuccess):
            raise TypeError("completed human scoring sheet loader returned an unsupported result")

        ingested = self._ingestor.ingest(decoded.document_bytes)
        if not isinstance(ingested, UserPromptOnlyCompletedHumanScoringSheet):
            return ingested
        return self._storage.store(
            StoreUserPromptOnlyCompletedHumanScoringSheetRequest(completed_sheet=ingested)
        )
