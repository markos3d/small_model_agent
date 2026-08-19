"""Decode exact contextual trace-set JSON into typed persisted evidence."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_set_json import (
    ContextualTraceSetDecodedEvidence,
    canonical_contextual_decoded_evidence_json_text,
    contextual_trace_set_json_identity,
)
from smc.domain.contextual_baseline_trace_set_json_decoding import (
    ContextualTraceSetJsonDecodingFailure,
    ContextualTraceSetJsonDecodingFailureReason,
    ContextualTraceSetJsonDecodingOutcome,
    ContextualTraceSetJsonDecodingResult,
    ContextualTraceSetJsonDecodingSuccess,
    contextual_trace_set_json_decoder_identity,
)

_UTF8_BOM = b"\xef\xbb\xbf"


class _DuplicateJsonObjectKeyError(ValueError):
    pass


class DeterministicContextualTraceSetJsonDecoder:
    """One explicitly baseline-bound decoder; no identity auto-detection or path invention."""

    def __init__(self, baseline_identity: BenchmarkBaselineIdentity) -> None:
        contextual_trace_set_json_identity(baseline_identity)
        self._baseline_identity = baseline_identity

    def decode(self, document_bytes: bytes) -> ContextualTraceSetJsonDecodingResult:
        if document_bytes.startswith(_UTF8_BOM):
            return self._failure(ContextualTraceSetJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED)
        try:
            text = document_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return self._failure(ContextualTraceSetJsonDecodingFailureReason.MALFORMED_UTF8)
        try:
            value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        except _DuplicateJsonObjectKeyError:
            return self._failure(
                ContextualTraceSetJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
            )
        except (json.JSONDecodeError, RecursionError):
            return self._failure(ContextualTraceSetJsonDecodingFailureReason.MALFORMED_JSON)

        expected_identity = contextual_trace_set_json_identity(self._baseline_identity)
        if _has_other_well_formed_identity(value, expected_identity.model_dump(mode="json")):
            return self._failure(
                ContextualTraceSetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY
            )
        try:
            evidence = ContextualTraceSetDecodedEvidence.model_validate(value)
        except (ValidationError, TypeError, ValueError):
            return self._failure(
                ContextualTraceSetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED
            )
        if evidence.baseline_identity is not self._baseline_identity:
            return self._failure(
                ContextualTraceSetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY
            )
        canonical = canonical_contextual_decoded_evidence_json_text(evidence).encode()
        if canonical != document_bytes:
            return self._failure(ContextualTraceSetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT)
        return ContextualTraceSetJsonDecodingSuccess(
            decoder_identity=contextual_trace_set_json_decoder_identity(self._baseline_identity),
            outcome=ContextualTraceSetJsonDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes,
            evidence=evidence,
        )

    def _failure(
        self, reason: ContextualTraceSetJsonDecodingFailureReason
    ) -> ContextualTraceSetJsonDecodingFailure:
        return ContextualTraceSetJsonDecodingFailure(
            decoder_identity=contextual_trace_set_json_decoder_identity(self._baseline_identity),
            outcome=ContextualTraceSetJsonDecodingOutcome.FAILED,
            reason=reason,
        )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonObjectKeyError
        result[key] = value
    return result


def _has_other_well_formed_identity(value: Any, expected: dict[str, object]) -> bool:
    if not isinstance(value, dict):
        return False
    identity = value.get("format_identity")
    if not isinstance(identity, dict):
        return False
    name = identity.get("name")
    version = identity.get("version")
    return isinstance(name, str) and type(version) is int and identity != expected
