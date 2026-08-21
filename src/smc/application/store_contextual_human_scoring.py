"""Atomically store and verify contextual completed sheets and scorer provenance."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf

from smc.application.contextual_human_scoring import ContextualHumanScoringSheetIngestor
from smc.application.ports.contextual_human_scoring_storage import (
    ContextualHumanScoringInvalidStoredEvidenceError,
    ContextualHumanScoringStoragePort,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import ContextualCompletedHumanScoringSheet
from smc.domain.contextual_human_scoring_storage import (
    CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    ContextualCompletedHumanScoringLookupResult,
    ContextualCompletedHumanScoringSheetFound,
    ContextualCompletedHumanScoringSheetNotFound,
    ContextualCompletedHumanScoringSheetStored,
    ContextualCompletedHumanScoringStoreResult,
    ContextualHumanScorerProvenance,
    ContextualHumanScoringStorageFailure,
    ContextualHumanScoringStorageFailureReason,
    ContextualHumanScoringStorageOutcome,
    create_contextual_human_scorer_provenance,
    decode_contextual_human_scorer_provenance,
)
from smc.domain.human_scorer_authentication import AuthenticatedHumanScorerPrincipal


class StoreAuthenticatedContextualHumanScoringSheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    completed_sheet: InstanceOf[ContextualCompletedHumanScoringSheet]
    authenticated_principal: InstanceOf[AuthenticatedHumanScorerPrincipal]


class GetContextualCompletedHumanScoringSheetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)


type ContextualHumanScorerProvenanceLookupResult = (
    tuple[ContextualCompletedHumanScoringSheet, ContextualHumanScorerProvenance]
    | ContextualCompletedHumanScoringSheetNotFound
    | ContextualHumanScoringStorageFailure
)


class ContextualHumanScoringStorageCoordinator:
    def __init__(
        self,
        storage: ContextualHumanScoringStoragePort,
        ingestor: ContextualHumanScoringSheetIngestor,
    ) -> None:
        self._storage = storage
        self._ingestor = ingestor

    def store_authenticated(
        self, request: StoreAuthenticatedContextualHumanScoringSheetRequest
    ) -> ContextualCompletedHumanScoringStoreResult:
        supplied = request.completed_sheet
        baseline = supplied.baseline_identity
        run_id = supplied.source_trace_document.evidence.run_id
        verified = self._ingestor.ingest(baseline, supplied.document_bytes)
        if not isinstance(verified, ContextualCompletedHumanScoringSheet) or (
            verified.source_trace_document != supplied.source_trace_document
            or verified.task_scores != supplied.task_scores
        ):
            return self._failure(
                baseline,
                run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_SOURCE_EVIDENCE,
            )
        provenance = create_contextual_human_scorer_provenance(
            baseline, run_id, request.authenticated_principal
        )
        try:
            existing = self._storage.create(
                baseline,
                run_id,
                supplied.document_bytes,
                provenance.document_bytes,
            )
        except ContextualHumanScoringInvalidStoredEvidenceError:
            return self._failure(
                baseline,
                run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                baseline,
                run_id,
                ContextualHumanScoringStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if existing is None:
            return self._stored(supplied)
        sheet_bytes, provenance_bytes = existing
        if sheet_bytes is None or provenance_bytes is None:
            return self._failure(
                baseline, run_id, ContextualHumanScoringStorageFailureReason.ALREADY_EXISTS
            )
        existing_sheet = self._ingestor.ingest(baseline, sheet_bytes)
        try:
            existing_provenance = decode_contextual_human_scorer_provenance(provenance_bytes)
        except (TypeError, ValueError):
            return self._failure(
                baseline,
                run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        if (
            isinstance(existing_sheet, ContextualCompletedHumanScoringSheet)
            and sheet_bytes == supplied.document_bytes
            and existing_provenance.document_bytes == provenance.document_bytes
        ):
            return self._stored(supplied)
        return self._failure(
            baseline, run_id, ContextualHumanScoringStorageFailureReason.ALREADY_EXISTS
        )

    def get(
        self, request: GetContextualCompletedHumanScoringSheetRequest
    ) -> ContextualCompletedHumanScoringLookupResult:
        documents = self._get_documents(request.baseline_identity, request.run_id)
        if isinstance(documents, ContextualHumanScoringStorageFailure):
            return documents
        sheet_bytes, provenance_bytes = documents
        if sheet_bytes is None and provenance_bytes is None:
            return ContextualCompletedHumanScoringSheetNotFound(
                format_identity=CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
                outcome=ContextualHumanScoringStorageOutcome.NOT_FOUND,
                baseline_identity=request.baseline_identity,
                run_id=request.run_id,
            )
        if sheet_bytes is None or provenance_bytes is None:
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        completed = self._ingestor.ingest(request.baseline_identity, sheet_bytes)
        if not isinstance(completed, ContextualCompletedHumanScoringSheet):
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        return ContextualCompletedHumanScoringSheetFound(
            format_identity=CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=ContextualHumanScoringStorageOutcome.FOUND,
            completed_sheet=completed,
        )

    def get_provenance(
        self, request: GetContextualCompletedHumanScoringSheetRequest
    ) -> ContextualHumanScorerProvenanceLookupResult:
        found = self.get(request)
        if not isinstance(found, ContextualCompletedHumanScoringSheetFound):
            return found
        documents = self._get_documents(request.baseline_identity, request.run_id)
        if isinstance(documents, ContextualHumanScoringStorageFailure):
            return documents
        _, provenance_bytes = documents
        assert provenance_bytes is not None
        try:
            provenance = decode_contextual_human_scorer_provenance(provenance_bytes)
        except (TypeError, ValueError):
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        if (
            provenance.baseline_identity is not request.baseline_identity
            or provenance.run_id != request.run_id
        ):
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        return found.completed_sheet, provenance

    def _get_documents(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> tuple[bytes | None, bytes | None] | ContextualHumanScoringStorageFailure:
        try:
            return self._storage.get(baseline, run_id)
        except ContextualHumanScoringInvalidStoredEvidenceError:
            reason = ContextualHumanScoringStorageFailureReason.INVALID_STORED_EVIDENCE
        except Exception:
            reason = ContextualHumanScoringStorageFailureReason.STORAGE_UNAVAILABLE
        return self._failure(baseline, run_id, reason)

    @staticmethod
    def _stored(
        sheet: ContextualCompletedHumanScoringSheet,
    ) -> ContextualCompletedHumanScoringSheetStored:
        return ContextualCompletedHumanScoringSheetStored(
            format_identity=CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=ContextualHumanScoringStorageOutcome.STORED,
            completed_sheet=sheet,
        )

    @staticmethod
    def _failure(
        baseline: BenchmarkBaselineIdentity,
        run_id: str,
        reason: ContextualHumanScoringStorageFailureReason,
    ) -> ContextualHumanScoringStorageFailure:
        return ContextualHumanScoringStorageFailure(
            format_identity=CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=ContextualHumanScoringStorageOutcome.FAILED,
            baseline_identity=baseline,
            run_id=run_id,
            reason=reason,
        )
