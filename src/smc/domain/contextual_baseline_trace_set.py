"""Complete task-keyed contextual trace set for one suite run."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_runtime_observation_set import (
    CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_trace import (
    CONTEXTUAL_BASELINE_RUN_ID_PATTERN,
    ContextualBaselineTrace,
    validate_canonical_contextual_baseline_trace,
)


class ContextualBaselineTraceSetFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_TRACE_SET_V1 = ContextualBaselineTraceSetFormatIdentity(
    name="canonical_contextual_baseline_trace_set", version=1
)


class ContextualBaselineTraceSet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineTraceSetFormatIdentity
    run_id: str = Field(pattern=CONTEXTUAL_BASELINE_RUN_ID_PATTERN, strict=True)
    source_observation_set: InstanceOf[ContextualBaselineRuntimeObservationSet]
    traces: tuple[InstanceOf[ContextualBaselineTrace], ...] = Field(min_length=1)

    @property
    def baseline_identity(self) -> BenchmarkBaselineIdentity:
        first = self.traces[0]
        return _trace_baseline(first)

    @model_validator(mode="after")
    def validate_set(self) -> ContextualBaselineTraceSet:
        _validate_contextual_trace_set(self, canonicalize=True)
        return self


def validate_canonical_contextual_baseline_trace_set(
    trace_set: ContextualBaselineTraceSet,
) -> None:
    _validate_contextual_trace_set(trace_set, canonicalize=False)


def _validate_contextual_trace_set(
    trace_set: ContextualBaselineTraceSet, *, canonicalize: bool
) -> None:
    if trace_set.format_identity != CANONICAL_CONTEXTUAL_BASELINE_TRACE_SET_V1:
        raise ValueError("contextual trace set requires the supported identity")
    if (
        trace_set.source_observation_set.format_identity
        != CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1
    ):
        raise ValueError("contextual trace set requires a canonical observation set")
    observations = trace_set.source_observation_set.observations
    observation_ids = tuple(item.source_attempt.task_id for item in observations)
    trace_ids = tuple(trace.task_id for trace in trace_set.traces)
    if len(set(trace_ids)) != len(trace_ids):
        raise ValueError("contextual trace set task IDs must be unique")
    if set(trace_ids).difference(observation_ids):
        raise ValueError("contextual trace set contains unknown task IDs")
    if set(observation_ids).difference(trace_ids):
        raise ValueError("contextual trace set is missing observation task IDs")
    by_id = {trace.task_id: trace for trace in trace_set.traces}
    canonical = tuple(by_id[task_id] for task_id in observation_ids)
    baselines: set[BenchmarkBaselineIdentity] = set()
    for observation, trace in zip(observations, canonical, strict=True):
        validate_canonical_contextual_baseline_trace(trace)
        if trace.run_id != trace_set.run_id:
            raise ValueError("contextual trace set requires one suite-run ID")
        if trace.source_observation is not observation:
            raise ValueError("contextual trace set must preserve its matching observation")
        if trace.source_attempt is not observation.source_attempt:
            raise ValueError("contextual trace set must preserve its matching attempt")
        baselines.add(_trace_baseline(trace))
    if len(baselines) != 1:
        raise ValueError("contextual trace set requires one derived baseline identity")
    if not canonicalize and trace_set.traces != canonical:
        raise ValueError("contextual trace set requires canonical trace order")
    if canonicalize:
        object.__setattr__(trace_set, "traces", canonical)


def _trace_baseline(trace: ContextualBaselineTrace) -> BenchmarkBaselineIdentity:
    specification = trace.source_attempt.invocation_result.source_run_specification
    return specification.source_preparation.source_preparation.baseline_identity
