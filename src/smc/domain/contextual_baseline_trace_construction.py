"""Closed failures for contextual trace and trace-set construction."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContextualBaselineTraceConstructionFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_TRACE_CONSTRUCTION_V1 = (
    ContextualBaselineTraceConstructionFormatIdentity(
        name="canonical_contextual_baseline_trace_construction", version=1
    )
)


class ContextualBaselineTraceConstructionOutcome(StrEnum):
    FAILED = "failed"


class ContextualBaselineTraceConstructionFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"
    NONCANONICAL_SOURCE_EVIDENCE = "noncanonical_source_evidence"
    DISCONNECTED_OBSERVATION = "disconnected_observation"
    INCOMPLETE_TRACE_SET = "incomplete_trace_set"


class ContextualBaselineTraceConstructionFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineTraceConstructionFormatIdentity
    outcome: ContextualBaselineTraceConstructionOutcome
    reason: ContextualBaselineTraceConstructionFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualBaselineTraceConstructionFailure:
        if self.format_identity != CANONICAL_CONTEXTUAL_BASELINE_TRACE_CONSTRUCTION_V1:
            raise ValueError("contextual trace construction requires its supported identity")
        if self.outcome is not ContextualBaselineTraceConstructionOutcome.FAILED:
            raise ValueError("contextual trace construction evidence must be failed")
        return self
