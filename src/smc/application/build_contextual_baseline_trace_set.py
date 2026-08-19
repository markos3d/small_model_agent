"""Build one complete contextual trace set from a completed observation set."""

from __future__ import annotations

from pydantic import ValidationError

from smc.domain.contextual_baseline_runtime_observation_set import (
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_trace import (
    CANONICAL_CONTEXTUAL_BASELINE_TRACE_V1,
    ContextualBaselineTrace,
)
from smc.domain.contextual_baseline_trace_construction import (
    CANONICAL_CONTEXTUAL_BASELINE_TRACE_CONSTRUCTION_V1,
    ContextualBaselineTraceConstructionFailure,
    ContextualBaselineTraceConstructionFailureReason,
    ContextualBaselineTraceConstructionOutcome,
)
from smc.domain.contextual_baseline_trace_set import (
    CANONICAL_CONTEXTUAL_BASELINE_TRACE_SET_V1,
    ContextualBaselineTraceSet,
)

type ContextualBaselineTraceSetConstructionResult = (
    ContextualBaselineTraceSet | ContextualBaselineTraceConstructionFailure
)


class DeterministicContextualBaselineTraceSetBuilder:
    def build(
        self, run_id: str, observations: ContextualBaselineRuntimeObservationSet
    ) -> ContextualBaselineTraceSetConstructionResult:
        traces: list[ContextualBaselineTrace] = []
        try:
            for observation in observations.observations:
                traces.append(
                    ContextualBaselineTrace(
                        format_identity=CANONICAL_CONTEXTUAL_BASELINE_TRACE_V1,
                        run_id=run_id,
                        source_attempt=observation.source_attempt,
                        source_observation=observation,
                    )
                )
            return ContextualBaselineTraceSet(
                format_identity=CANONICAL_CONTEXTUAL_BASELINE_TRACE_SET_V1,
                run_id=run_id,
                source_observation_set=observations,
                traces=tuple(traces),
            )
        except ValidationError:
            reason = (
                ContextualBaselineTraceConstructionFailureReason.INVALID_RUN_ID
                if not traces
                else ContextualBaselineTraceConstructionFailureReason.NONCANONICAL_SOURCE_EVIDENCE
            )
            return ContextualBaselineTraceConstructionFailure(
                format_identity=CANONICAL_CONTEXTUAL_BASELINE_TRACE_CONSTRUCTION_V1,
                outcome=ContextualBaselineTraceConstructionOutcome.FAILED,
                reason=reason,
            )
