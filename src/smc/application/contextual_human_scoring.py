"""Produce and ingest contextual human sheets through one baseline-aware lookup."""

from __future__ import annotations

import re

from smc.application.decode_contextual_human_scoring_sheet_json import (
    DeterministicContextualHumanScoringSheetJsonDecoder,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    GetContextualTraceSetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import (
    CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_V1,
    CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1,
    ContextualCompletedHumanRubricScores,
    ContextualCompletedHumanScoringSheet,
    ContextualHumanScoringSheetDecodingFailure,
    ContextualHumanScoringSheetDecodingSuccess,
    ContextualHumanScoringSheetIngestionFailure,
    ContextualHumanScoringSheetIngestionFailureReason,
    ContextualHumanScoringSheetIngestionOutcome,
    ContextualHumanScoringSheetJsonDocument,
    ContextualTaskHumanScores,
    canonical_contextual_human_scoring_sheet_json_text,
    validate_contextual_human_scoring_baseline,
)
from smc.domain.contextual_trace_storage import (
    ContextualTraceSetFound,
    ContextualTraceSetNotFound,
    ContextualTraceStorageFailure,
)

_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


type ContextualHumanScoringSheetProductionResult = (
    ContextualHumanScoringSheetJsonDocument
    | ContextualTraceSetNotFound
    | ContextualTraceStorageFailure
)
type ContextualHumanScoringSheetIngestionResult = (
    ContextualCompletedHumanScoringSheet
    | ContextualHumanScoringSheetDecodingFailure
    | ContextualHumanScoringSheetIngestionFailure
    | ContextualTraceSetNotFound
    | ContextualTraceStorageFailure
)


class ContextualHumanScoringSheetProducer:
    def __init__(self, storage: ContextualTraceSetStorageCoordinator) -> None:
        self._storage = storage

    def produce(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> ContextualHumanScoringSheetProductionResult:
        validate_contextual_human_scoring_baseline(baseline)
        lookup = self._storage.get(
            GetContextualTraceSetRequest(baseline_identity=baseline, run_id=run_id)
        )
        if not isinstance(lookup, ContextualTraceSetFound):
            return lookup
        return ContextualHumanScoringSheetJsonDocument(
            source_trace_document=lookup.source_decoding,
            serializer_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1,
            media_type="application/json",
            encoding="utf-8",
            text=canonical_contextual_human_scoring_sheet_json_text(
                lookup.source_decoding.evidence
            ),
        )


class ContextualHumanScoringSheetIngestor:
    def __init__(self, storage: ContextualTraceSetStorageCoordinator) -> None:
        self._storage = storage
        self._decoder = DeterministicContextualHumanScoringSheetJsonDecoder()

    def ingest(
        self, baseline: BenchmarkBaselineIdentity, document_bytes: bytes
    ) -> ContextualHumanScoringSheetIngestionResult:
        validate_contextual_human_scoring_baseline(baseline)
        decoded = self._decoder.decode(document_bytes)
        if not isinstance(decoded, ContextualHumanScoringSheetDecodingSuccess):
            return decoded
        document = decoded.document
        if document.baseline_identity is not baseline:
            return _ingestion_failure(
                baseline,
                document.run_id,
                ContextualHumanScoringSheetIngestionFailureReason.BASELINE_MISMATCH,
            )
        lookup = self._storage.get(
            GetContextualTraceSetRequest(baseline_identity=baseline, run_id=document.run_id)
        )
        if not isinstance(lookup, ContextualTraceSetFound):
            return lookup
        source = lookup.source_decoding.evidence
        identities = tuple(item.trace_identity for item in document.task_scoring_items)
        expected_ids = tuple(item.task_id for item in source.task_traces)
        if tuple(item.task_id for item in identities) != expected_ids or any(
            item.run_id != source.run_id for item in identities
        ):
            return _ingestion_failure(
                baseline,
                document.run_id,
                ContextualHumanScoringSheetIngestionFailureReason.SOURCE_EVIDENCE_MISMATCH,
            )
        scores = {item.trace_identity.task_id: item.scores for item in document.task_scoring_items}
        if (
            document_bytes
            != canonical_contextual_human_scoring_sheet_json_text(source, scores).encode()
        ):
            return _ingestion_failure(
                baseline,
                document.run_id,
                ContextualHumanScoringSheetIngestionFailureReason.SOURCE_EVIDENCE_MISMATCH,
            )
        if any(
            score is None
            for item in document.task_scoring_items
            for score in item.scores.model_dump().values()
        ):
            return _ingestion_failure(
                baseline,
                document.run_id,
                ContextualHumanScoringSheetIngestionFailureReason.INCOMPLETE_SCORES,
            )
        return ContextualCompletedHumanScoringSheet(
            format_identity=CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_V1,
            baseline_identity=baseline,
            document_bytes=document_bytes,
            source_trace_document=lookup.source_decoding,
            task_scores=tuple(
                ContextualTaskHumanScores(
                    task_id=item.trace_identity.task_id,
                    scores=ContextualCompletedHumanRubricScores.model_validate(
                        item.scores.model_dump()
                    ),
                )
                for item in document.task_scoring_items
            ),
        )


def _ingestion_failure(
    baseline: BenchmarkBaselineIdentity,
    run_id: str,
    reason: ContextualHumanScoringSheetIngestionFailureReason,
) -> ContextualHumanScoringSheetIngestionFailure:
    from smc.domain.contextual_human_scoring_sheet import (
        CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_INGESTION_V1,
    )

    return ContextualHumanScoringSheetIngestionFailure(
        format_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_INGESTION_V1,
        outcome=ContextualHumanScoringSheetIngestionOutcome.FAILED,
        reason=reason,
        baseline_identity=baseline,
        run_id=run_id,
    )
