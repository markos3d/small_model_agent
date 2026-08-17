from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.domain.user_prompt_only_runtime_observation_set import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
    UserPromptOnlyRuntimeObservationSet,
)
from smc.domain.user_prompt_only_trace import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
    UserPromptOnlyTrace,
)
from smc.domain.user_prompt_only_trace_set import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
    UserPromptOnlyTraceSet,
    UserPromptOnlyTraceSetFormatIdentity,
)
from tests.unit.test_user_prompt_only_runtime_observation_set import _attempt_set, _observation


def _observation_set() -> UserPromptOnlyRuntimeObservationSet:
    attempt_set = _attempt_set()
    return UserPromptOnlyRuntimeObservationSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
        source_attempt_set=attempt_set,
        observations=tuple(_observation(attempt) for attempt in attempt_set.task_attempts),
    )


def _trace_set(run_id: str = "suite-run-001") -> UserPromptOnlyTraceSet:
    observation_set = _observation_set()
    traces = tuple(
        UserPromptOnlyTrace(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
            run_id=run_id,
            source_attempt=observation.source_attempt,
            source_observation=observation,
        )
        for observation in observation_set.observations
    )
    return UserPromptOnlyTraceSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
        run_id=run_id,
        source_observation_set=observation_set,
        traces=tuple(reversed(traces)),
    )


def test_trace_set_preserves_complete_chain_in_canonical_task_order() -> None:
    trace_set = _trace_set()

    assert trace_set.run_id == "suite-run-001"
    assert tuple(trace.task_id for trace in trace_set.traces) == tuple(
        observation.source_attempt.task_id
        for observation in trace_set.source_observation_set.observations
    )
    for observation, trace in zip(
        trace_set.source_observation_set.observations, trace_set.traces, strict=True
    ):
        assert trace.source_observation is observation
        assert trace.source_attempt is observation.source_attempt
        assert (
            trace.source_attempt.invocation_result is observation.source_attempt.invocation_result
        )
    with pytest.raises(ValidationError):
        trace_set.traces = ()


def test_trace_set_rejects_duplicate_missing_and_unknown_traces() -> None:
    valid = _trace_set()
    first, second = valid.traces

    with pytest.raises(ValidationError, match="task IDs must be unique"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=(first, first.model_copy()),
        )
    with pytest.raises(ValidationError, match="missing observation task IDs"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=(first,),
        )
    unknown_attempt = second.source_attempt.model_copy(update={"task_id": "unknown-task"})
    unknown = second.model_copy(update={"source_attempt": unknown_attempt})
    with pytest.raises(ValidationError, match="unknown task IDs"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=(first, unknown),
        )


def test_trace_set_rejects_mismatched_run_and_disconnected_evidence() -> None:
    valid = _trace_set()
    first, second = valid.traces

    with pytest.raises(ValidationError, match="one suite-run ID"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=(first.model_copy(update={"run_id": "another-run"}), second),
        )
    disconnected = first.model_copy(
        update={"source_observation": first.source_observation.model_copy(deep=True)}
    )
    with pytest.raises(ValidationError, match="exact attempt/observation continuity"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=(disconnected, second),
        )


def test_trace_set_rejects_noncanonical_source_trace_and_set_evidence() -> None:
    valid = _trace_set()
    first, second = valid.traces
    noncanonical_source = valid.source_observation_set.model_copy(
        update={"observations": tuple(reversed(valid.source_observation_set.observations))}
    )
    with pytest.raises(ValidationError, match="canonical observation order"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=noncanonical_source,
            traces=valid.traces,
        )
    bad_trace = first.model_copy(
        update={"format_identity": first.format_identity.model_copy(update={"version": 2})}
    )
    with pytest.raises(ValidationError, match="trace requires"):
        UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=(bad_trace, second),
        )
    with pytest.raises(ValidationError, match="supported format identity"):
        UserPromptOnlyTraceSet(
            format_identity=UserPromptOnlyTraceSetFormatIdentity(
                name="canonical_user_prompt_only_trace_set", version=2
            ),
            run_id=valid.run_id,
            source_observation_set=valid.source_observation_set,
            traces=valid.traces,
        )
