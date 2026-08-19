"""One immutable task trace for a contextual baseline suite run."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.contextual_baseline_execution_attempt_set import (
    ContextualBaselineTaskExecutionAttempt,
    validate_canonical_contextual_baseline_execution_attempt,
)
from smc.domain.contextual_baseline_runtime_observation import (
    ContextualBaselineRuntimeObservation,
    validate_canonical_contextual_baseline_runtime_observation,
)

CONTEXTUAL_BASELINE_RUN_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class ContextualBaselineTraceFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_TRACE_V1 = ContextualBaselineTraceFormatIdentity(
    name="canonical_contextual_baseline_trace", version=1
)


class ContextualBaselineTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineTraceFormatIdentity
    run_id: str = Field(pattern=CONTEXTUAL_BASELINE_RUN_ID_PATTERN, strict=True)
    source_attempt: InstanceOf[ContextualBaselineTaskExecutionAttempt]
    source_observation: InstanceOf[ContextualBaselineRuntimeObservation]

    @property
    def task_id(self) -> str:
        return self.source_attempt.task_id

    @property
    def trace_key(self) -> tuple[str, str]:
        return self.run_id, self.task_id

    @model_validator(mode="after")
    def validate_trace(self) -> ContextualBaselineTrace:
        validate_canonical_contextual_baseline_trace(self)
        return self


def validate_canonical_contextual_baseline_trace(trace: ContextualBaselineTrace) -> None:
    if trace.format_identity != CANONICAL_CONTEXTUAL_BASELINE_TRACE_V1:
        raise ValueError("contextual trace requires the supported identity")
    validate_canonical_contextual_baseline_execution_attempt(trace.source_attempt)
    validate_canonical_contextual_baseline_runtime_observation(trace.source_observation)
    if trace.source_observation.source_attempt is not trace.source_attempt:
        raise ValueError("contextual trace requires exact attempt/observation continuity")
