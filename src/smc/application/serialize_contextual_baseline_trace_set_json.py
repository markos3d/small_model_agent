"""Serialize one canonical contextual trace set to its baseline-specific JSON."""

from __future__ import annotations

from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from smc.domain.contextual_baseline_trace_set_json import (
    ContextualTraceSetJsonDocument,
    ContextualTraceSetJsonSerializationFailure,
    ContextualTraceSetJsonSerializationFailureReason,
    ContextualTraceSetJsonSerializationOutcome,
    canonical_contextual_trace_set_json_text,
    contextual_trace_set_json_identity,
)

type ContextualTraceSetJsonSerializationResult = (
    ContextualTraceSetJsonDocument | ContextualTraceSetJsonSerializationFailure
)


class DeterministicContextualTraceSetJsonSerializer:
    def serialize(
        self, trace_set: ContextualBaselineTraceSet
    ) -> ContextualTraceSetJsonSerializationResult:
        try:
            identity = contextual_trace_set_json_identity(trace_set.baseline_identity)
            text = canonical_contextual_trace_set_json_text(trace_set)
        except (AttributeError, TypeError, ValueError):
            return ContextualTraceSetJsonSerializationFailure(
                outcome=ContextualTraceSetJsonSerializationOutcome.FAILED,
                reason=ContextualTraceSetJsonSerializationFailureReason.NONCANONICAL_TRACE_SET,
            )
        return ContextualTraceSetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=identity,
            media_type="application/json",
            encoding="utf-8",
            text=text,
        )
