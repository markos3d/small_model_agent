"""Coordinate immutable completed human-scoring-sheet persistence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.ports.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError,
    UserPromptOnlyCompletedHumanScoringSheetStoragePort,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetLookupResult,
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
    UserPromptOnlyCompletedHumanScoringSheetStored,
    UserPromptOnlyCompletedHumanScoringSheetStoreResult,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)


class StoreUserPromptOnlyCompletedHumanScoringSheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]


class GetUserPromptOnlyCompletedHumanScoringSheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)


class UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator:
    """Own verification, immutable-create semantics, reads, and failure closure."""

    def __init__(
        self,
        storage: UserPromptOnlyCompletedHumanScoringSheetStoragePort,
        trace_storage: UserPromptOnlyTraceSetStorageCoordinator,
    ) -> None:
        self._storage = storage
        self._ingestor = UserPromptOnlyHumanScoringSheetIngestor(trace_storage)

    def store(
        self,
        request: StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    ) -> UserPromptOnlyCompletedHumanScoringSheetStoreResult:
        supplied = request.completed_sheet
        run_id = supplied.source_trace_set.run_id
        verified = self._ingestor.ingest(supplied.document_bytes)
        if not isinstance(verified, UserPromptOnlyCompletedHumanScoringSheet):
            return self._verification_failure(run_id, verified, supplied=True)
        if (
            verified.source_trace_set != supplied.source_trace_set
            or verified.task_scores != supplied.task_scores
        ):
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_SOURCE_EVIDENCE,
            )

        try:
            existing_bytes = self._storage.create(run_id, supplied.document_bytes)
        except UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if existing_bytes is None:
            return self._stored(supplied)

        existing = self._ingestor.ingest(existing_bytes)
        if not isinstance(existing, UserPromptOnlyCompletedHumanScoringSheet):
            return self._verification_failure(run_id, existing, supplied=False)
        if existing.source_trace_set.run_id != run_id:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        if existing_bytes == supplied.document_bytes:
            return self._stored(supplied)
        return self._failure(
            run_id,
            UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.ALREADY_EXISTS,
        )

    def get(
        self,
        request: GetUserPromptOnlyCompletedHumanScoringSheetRequest,
    ) -> UserPromptOnlyCompletedHumanScoringSheetLookupResult:
        try:
            document_bytes = self._storage.get(request.run_id)
        except UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError:
            return self._failure(
                request.run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                request.run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if document_bytes is None:
            return UserPromptOnlyCompletedHumanScoringSheetNotFound(
                format_identity=(
                    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1
                ),
                outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.NOT_FOUND,
                run_id=request.run_id,
            )

        completed = self._ingestor.ingest(document_bytes)
        if not isinstance(completed, UserPromptOnlyCompletedHumanScoringSheet):
            return self._verification_failure(request.run_id, completed, supplied=False)
        if completed.source_trace_set.run_id != request.run_id:
            return self._failure(
                request.run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        return UserPromptOnlyCompletedHumanScoringSheetFound(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FOUND,
            completed_sheet=completed,
        )

    @staticmethod
    def _verification_failure(
        run_id: str,
        result: object,
        *,
        supplied: bool,
    ) -> UserPromptOnlyCompletedHumanScoringSheetStorageFailure:
        if (
            isinstance(result, UserPromptOnlyTraceStorageFailure)
            and result.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
        ):
            reason = (
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE
            )
        else:
            reason = (
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_SOURCE_EVIDENCE
                if supplied
                else (
                    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE
                )
            )
        return UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator._failure(run_id, reason)

    @staticmethod
    def _stored(
        completed_sheet: UserPromptOnlyCompletedHumanScoringSheet,
    ) -> UserPromptOnlyCompletedHumanScoringSheetStored:
        return UserPromptOnlyCompletedHumanScoringSheetStored(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.STORED,
            completed_sheet=completed_sheet,
        )

    @staticmethod
    def _failure(
        run_id: str,
        reason: UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason,
    ) -> UserPromptOnlyCompletedHumanScoringSheetStorageFailure:
        return UserPromptOnlyCompletedHumanScoringSheetStorageFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FAILED,
            run_id=run_id,
            reason=reason,
        )
