"""Coordinate atomic scorer provenance creation and sanitized lookup."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, InstanceOf

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.ports.human_scorer_provenance_storage import (
    HumanScorerProvenanceInvalidStoredEvidenceError,
    HumanScorerProvenanceJointStoragePort,
    HumanScorerProvenanceStoragePort,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    GetUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.domain.human_scorer_authentication import AuthenticatedHumanScorerPrincipal
from smc.domain.human_scorer_provenance import (
    CANONICAL_HUMAN_SCORER_PROVENANCE_STORAGE_V1,
    HumanScorerProvenanceFound,
    HumanScorerProvenanceLookupResult,
    HumanScorerProvenanceNotFound,
    HumanScorerProvenanceStorageFailure,
    HumanScorerProvenanceStorageFailureReason,
    HumanScorerProvenanceStorageOutcome,
    create_human_scorer_provenance,
    decode_canonical_human_scorer_provenance,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)

_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class StoreAuthenticatedHumanScoringSheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]
    authenticated_principal: InstanceOf[AuthenticatedHumanScorerPrincipal]


class AtomicHumanScorerProvenanceStorageCoordinator:
    def __init__(
        self,
        storage: HumanScorerProvenanceJointStoragePort,
        ingestor: UserPromptOnlyHumanScoringSheetIngestor,
    ) -> None:
        self._storage = storage
        self._ingestor = ingestor

    def store(
        self, request: StoreAuthenticatedHumanScoringSheetRequest
    ) -> (
        UserPromptOnlyCompletedHumanScoringSheetStored
        | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    ):
        supplied = request.completed_sheet
        run_id = supplied.source_trace_set.run_id
        verified = self._ingestor.ingest(supplied.document_bytes)
        if not isinstance(verified, UserPromptOnlyCompletedHumanScoringSheet):
            reason = (
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE
                if isinstance(verified, UserPromptOnlyTraceStorageFailure)
                and verified.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
                else (
                    UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_SOURCE_EVIDENCE
                )
            )
            return self._failure(run_id, reason)
        if (
            verified.source_trace_set != supplied.source_trace_set
            or verified.task_scores != supplied.task_scores
        ):
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_SOURCE_EVIDENCE,
            )
        provenance = create_human_scorer_provenance(run_id, request.authenticated_principal)
        try:
            existing = self._storage.create(
                run_id, supplied.document_bytes, provenance.document_bytes
            )
        except HumanScorerProvenanceInvalidStoredEvidenceError:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if existing is None:
            return self._stored(supplied)
        sheet_bytes, provenance_bytes = existing
        if sheet_bytes is None or provenance_bytes is None:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.ALREADY_EXISTS,
            )
        stored_sheet = self._ingestor.ingest(sheet_bytes)
        try:
            stored_provenance = decode_canonical_human_scorer_provenance(provenance_bytes)
        except Exception:
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        if (
            not isinstance(stored_sheet, UserPromptOnlyCompletedHumanScoringSheet)
            or stored_sheet.source_trace_set.run_id != run_id
            or stored_provenance.run_id != run_id
        ):
            return self._failure(
                run_id,
                UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        if sheet_bytes == supplied.document_bytes and provenance_bytes == provenance.document_bytes:
            return self._stored(supplied)
        return self._failure(
            run_id,
            UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.ALREADY_EXISTS,
        )

    @staticmethod
    def _stored(
        sheet: UserPromptOnlyCompletedHumanScoringSheet,
    ) -> UserPromptOnlyCompletedHumanScoringSheetStored:
        return UserPromptOnlyCompletedHumanScoringSheetStored(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.STORED,
            completed_sheet=sheet,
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


class HumanScorerProvenanceStorageCoordinator:
    def __init__(
        self,
        storage: HumanScorerProvenanceStoragePort,
        completed_sheet_storage: UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
    ) -> None:
        self._storage = storage
        self._completed_sheet_storage = completed_sheet_storage

    def get(self, run_id: str) -> HumanScorerProvenanceLookupResult:
        if not _RUN_ID.fullmatch(run_id):
            return self._failure(run_id, HumanScorerProvenanceStorageFailureReason.INVALID_RUN_ID)
        try:
            document_bytes = self._storage.get(run_id)
        except HumanScorerProvenanceInvalidStoredEvidenceError:
            return self._failure(
                run_id, HumanScorerProvenanceStorageFailureReason.INVALID_STORED_EVIDENCE
            )
        except Exception:
            return self._failure(
                run_id, HumanScorerProvenanceStorageFailureReason.STORAGE_UNAVAILABLE
            )
        if document_bytes is None:
            return HumanScorerProvenanceNotFound(
                format_identity=CANONICAL_HUMAN_SCORER_PROVENANCE_STORAGE_V1,
                outcome=HumanScorerProvenanceStorageOutcome.NOT_FOUND,
                run_id=run_id,
            )
        try:
            provenance = decode_canonical_human_scorer_provenance(document_bytes)
        except Exception:
            return self._failure(
                run_id, HumanScorerProvenanceStorageFailureReason.INVALID_STORED_EVIDENCE
            )
        if provenance.run_id != run_id:
            return self._failure(
                run_id, HumanScorerProvenanceStorageFailureReason.INVALID_STORED_EVIDENCE
            )
        completed = self._completed_sheet_storage.get(
            GetUserPromptOnlyCompletedHumanScoringSheetRequest(run_id=run_id)
        )
        if isinstance(completed, UserPromptOnlyCompletedHumanScoringSheetStorageFailure):
            reason = (
                HumanScorerProvenanceStorageFailureReason.STORAGE_UNAVAILABLE
                if completed.reason
                is UserPromptOnlyCompletedHumanScoringSheetStorageFailureReason.STORAGE_UNAVAILABLE
                else HumanScorerProvenanceStorageFailureReason.INVALID_STORED_EVIDENCE
            )
            return self._failure(run_id, reason)
        if not isinstance(completed, UserPromptOnlyCompletedHumanScoringSheetFound):
            return self._failure(
                run_id, HumanScorerProvenanceStorageFailureReason.INVALID_STORED_EVIDENCE
            )
        return HumanScorerProvenanceFound(
            format_identity=CANONICAL_HUMAN_SCORER_PROVENANCE_STORAGE_V1,
            outcome=HumanScorerProvenanceStorageOutcome.FOUND,
            provenance=provenance,
            completed_sheet=completed.completed_sheet,
        )

    @staticmethod
    def _failure(
        run_id: str, reason: HumanScorerProvenanceStorageFailureReason
    ) -> HumanScorerProvenanceStorageFailure:
        return HumanScorerProvenanceStorageFailure(
            format_identity=CANONICAL_HUMAN_SCORER_PROVENANCE_STORAGE_V1,
            outcome=HumanScorerProvenanceStorageOutcome.FAILED,
            run_id=run_id,
            reason=reason,
        )
