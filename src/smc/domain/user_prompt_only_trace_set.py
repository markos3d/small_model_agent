"""Closed Phase 5 contract for one task-keyed user-prompt-only trace set."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_runtime_observation_set import (
    UserPromptOnlyRuntimeObservationSet,
    validate_canonical_user_prompt_only_runtime_observation_set,
)
from smc.domain.user_prompt_only_trace import (
    UserPromptOnlyTrace,
    validate_canonical_user_prompt_only_trace,
)


class UserPromptOnlyTraceSetFormatIdentity(BaseModel):
    """Stable name and version of the suite-run trace-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1 = UserPromptOnlyTraceSetFormatIdentity(
    name="canonical_user_prompt_only_trace_set",
    version=1,
)


class UserPromptOnlyTraceSet(BaseModel):
    """Exactly one unchanged task trace per observation in one suite run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceSetFormatIdentity
    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    source_observation_set: InstanceOf[UserPromptOnlyRuntimeObservationSet]
    traces: tuple[InstanceOf[UserPromptOnlyTrace], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_contract(self) -> UserPromptOnlyTraceSet:
        _validate_user_prompt_only_trace_set(self, canonicalize=True)
        return self


def validate_canonical_user_prompt_only_trace_set(trace_set: UserPromptOnlyTraceSet) -> None:
    """Fail closed unless a suite run retains exactly one trace per observation."""

    _validate_user_prompt_only_trace_set(trace_set, canonicalize=False)


def _validate_user_prompt_only_trace_set(
    trace_set: UserPromptOnlyTraceSet,
    *,
    canonicalize: bool,
) -> None:

    if trace_set.format_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1:
        raise ValueError("user-prompt-only trace set requires the supported format identity")
    validate_canonical_user_prompt_only_runtime_observation_set(trace_set.source_observation_set)

    observations = trace_set.source_observation_set.observations
    observation_task_ids = tuple(observation.source_attempt.task_id for observation in observations)
    trace_task_ids = tuple(trace.task_id for trace in trace_set.traces)
    if len(set(trace_task_ids)) != len(trace_task_ids):
        raise ValueError("user-prompt-only trace set task IDs must be unique")
    if set(trace_task_ids).difference(observation_task_ids):
        raise ValueError("user-prompt-only trace set contains unknown task IDs")
    if set(observation_task_ids).difference(trace_task_ids):
        raise ValueError("user-prompt-only trace set is missing observation task IDs")

    traces_by_task_id = {trace.task_id: trace for trace in trace_set.traces}
    canonical_traces = tuple(traces_by_task_id[task_id] for task_id in observation_task_ids)
    for observation, trace in zip(observations, canonical_traces, strict=True):
        validate_canonical_user_prompt_only_trace(trace)
        if trace.run_id != trace_set.run_id:
            raise ValueError("user-prompt-only trace set requires one suite-run ID")
        if trace.source_observation is not observation:
            raise ValueError("user-prompt-only trace set must preserve its matching observation")
        if trace.source_attempt is not observation.source_attempt:
            raise ValueError("user-prompt-only trace set must preserve its matching attempt")

    if not canonicalize and trace_set.traces != canonical_traces:
        raise ValueError("user-prompt-only trace set requires canonical trace order")
    if canonicalize:
        object.__setattr__(trace_set, "traces", canonical_traces)
