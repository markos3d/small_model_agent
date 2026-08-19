"""Coordinate immutable contextual trace-document storage and lookup."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.application.decode_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonDecoder,
)
from smc.application.ports.contextual_trace_set_document_storage import (
    ContextualTraceSetDocumentStoragePort,
    ContextualTraceSetInvalidStoredEvidenceError,
)
from smc.application.serialize_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonSerializer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_set import (
    ContextualBaselineTraceSet,
    validate_canonical_contextual_baseline_trace_set,
)
from smc.domain.contextual_baseline_trace_set_json import ContextualTraceSetJsonDocument
from smc.domain.contextual_baseline_trace_set_json_decoding import (
    ContextualTraceSetJsonDecodingSuccess,
)
from smc.domain.contextual_trace_storage import (
    CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1,
    ContextualTraceLookupResult,
    ContextualTraceSetFound,
    ContextualTraceSetNotFound,
    ContextualTraceSetStored,
    ContextualTraceStorageFailure,
    ContextualTraceStorageFailureReason,
    ContextualTraceStorageOutcome,
    ContextualTraceStoreResult,
    validate_contextual_storage_baseline,
)


class StoreContextualTraceSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    trace_set: InstanceOf[ContextualBaselineTraceSet]


class GetContextualTraceSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)

    @model_validator(mode="after")
    def validate_request(self) -> GetContextualTraceSetRequest:
        validate_contextual_storage_baseline(self.baseline_identity)
        return self


class ContextualTraceSetStorageCoordinator:
    def __init__(self, storage: ContextualTraceSetDocumentStoragePort) -> None:
        self._storage = storage
        self._serializer = DeterministicContextualTraceSetJsonSerializer()

    def store(self, request: StoreContextualTraceSetRequest) -> ContextualTraceStoreResult:
        trace_set = request.trace_set
        validate_canonical_contextual_baseline_trace_set(trace_set)
        baseline = trace_set.baseline_identity
        validate_contextual_storage_baseline(baseline)
        document = self._serializer.serialize(trace_set)
        if not isinstance(document, ContextualTraceSetJsonDocument):
            raise ValueError("canonical contextual trace set must serialize")
        document_bytes = document.text.encode(document.encoding)
        try:
            occupied = self._storage.create(baseline, trace_set.run_id, document_bytes)
        except ContextualTraceSetInvalidStoredEvidenceError:
            return self._failure(
                baseline,
                trace_set.run_id,
                ContextualTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                baseline,
                trace_set.run_id,
                ContextualTraceStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if occupied is None or occupied == document_bytes:
            return ContextualTraceSetStored(
                format_identity=CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1,
                outcome=ContextualTraceStorageOutcome.STORED,
                source_trace_set=trace_set,
            )
        if self._decode(occupied, baseline, trace_set.run_id) is None:
            return self._failure(
                baseline,
                trace_set.run_id,
                ContextualTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        return self._failure(
            baseline,
            trace_set.run_id,
            ContextualTraceStorageFailureReason.ALREADY_EXISTS,
        )

    def get(self, request: GetContextualTraceSetRequest) -> ContextualTraceLookupResult:
        try:
            document_bytes = self._storage.get(request.baseline_identity, request.run_id)
        except ContextualTraceSetInvalidStoredEvidenceError:
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualTraceStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if document_bytes is None:
            return ContextualTraceSetNotFound(
                format_identity=CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1,
                outcome=ContextualTraceStorageOutcome.NOT_FOUND,
                baseline_identity=request.baseline_identity,
                run_id=request.run_id,
            )
        decoded = self._decode(document_bytes, request.baseline_identity, request.run_id)
        if decoded is None:
            return self._failure(
                request.baseline_identity,
                request.run_id,
                ContextualTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        return ContextualTraceSetFound(
            format_identity=CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1,
            outcome=ContextualTraceStorageOutcome.FOUND,
            baseline_identity=request.baseline_identity,
            source_decoding=decoded,
        )

    @staticmethod
    def _decode(
        document_bytes: bytes,
        baseline: BenchmarkBaselineIdentity,
        run_id: str,
    ) -> ContextualTraceSetJsonDecodingSuccess | None:
        decoded = DeterministicContextualTraceSetJsonDecoder(baseline).decode(document_bytes)
        if not isinstance(decoded, ContextualTraceSetJsonDecodingSuccess):
            return None
        if decoded.evidence.run_id != run_id:
            return None
        return decoded

    @staticmethod
    def _failure(
        baseline: BenchmarkBaselineIdentity,
        run_id: str,
        reason: ContextualTraceStorageFailureReason,
    ) -> ContextualTraceStorageFailure:
        return ContextualTraceStorageFailure(
            format_identity=CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1,
            outcome=ContextualTraceStorageOutcome.FAILED,
            baseline_identity=baseline,
            run_id=run_id,
            reason=reason,
        )
