from __future__ import annotations

from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.domain.user_prompt_only_trace_construction import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
    UserPromptOnlyTraceConstructionFailure,
    UserPromptOnlyTraceConstructionFailureReason,
    UserPromptOnlyTraceConstructionOutcome,
)
from smc.domain.user_prompt_only_trace_set import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
    UserPromptOnlyTraceSet,
)
from tests.unit.test_user_prompt_only_trace_set import _observation_set


def test_set_builder_creates_one_trace_per_observation_in_source_task_order() -> None:
    observation_set = _observation_set()
    builder = DeterministicUserPromptOnlyTraceSetBuilder()

    trace_set = builder.build("suite-run-001", observation_set)

    assert isinstance(trace_set, UserPromptOnlyTraceSet)
    assert trace_set.format_identity == CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1
    assert trace_set.run_id == "suite-run-001"
    assert trace_set.source_observation_set is observation_set
    assert len(trace_set.traces) == len(observation_set.observations)
    assert tuple(trace.task_id for trace in trace_set.traces) == tuple(
        observation.source_attempt.task_id for observation in observation_set.observations
    )
    for observation, trace in zip(observation_set.observations, trace_set.traces, strict=True):
        assert trace.run_id == "suite-run-001"
        assert trace.source_observation is observation
        assert trace.source_attempt is observation.source_attempt
        assert trace.source_observation.runtime_evidence is observation.runtime_evidence


def test_set_builder_preserves_the_complete_source_chain_by_identity() -> None:
    observation_set = _observation_set()
    builder = DeterministicUserPromptOnlyTraceSetBuilder()

    trace_set = builder.build("suite-run-001", observation_set)

    assert isinstance(trace_set, UserPromptOnlyTraceSet)
    attempt_set = trace_set.source_observation_set.source_attempt_set
    assert attempt_set is observation_set.source_attempt_set
    assert attempt_set.source_suite is observation_set.source_attempt_set.source_suite
    for attempt, trace in zip(attempt_set.task_attempts, trace_set.traces, strict=True):
        assert trace.source_attempt is attempt
        assert trace.source_attempt.invocation_result is attempt.invocation_result


def test_set_builder_fails_closed_on_noncanonical_observation_set() -> None:
    observation_set = _observation_set()
    builder = DeterministicUserPromptOnlyTraceSetBuilder()

    noncanonical = observation_set.model_copy(
        update={"observations": tuple(reversed(observation_set.observations))}
    )
    disconnected = observation_set.model_copy(
        update={"source_attempt_set": observation_set.source_attempt_set.model_copy(deep=True)}
    )

    for failure in (
        builder.build("suite-run-001", noncanonical),
        builder.build("suite-run-001", disconnected),
    ):
        assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)
        assert failure.format_identity == CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1
        assert failure.outcome is UserPromptOnlyTraceConstructionOutcome.FAILED
        assert failure.reason is (
            UserPromptOnlyTraceConstructionFailureReason.NONCANONICAL_SOURCE_EVIDENCE
        )


def test_set_builder_fails_closed_on_invalid_run_id_without_partial_output() -> None:
    observation_set = _observation_set()
    builder = DeterministicUserPromptOnlyTraceSetBuilder()

    for run_id in ("", " invalid", "run id"):
        failure = builder.build(run_id, observation_set)
        assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)
        assert failure.reason is UserPromptOnlyTraceConstructionFailureReason.INVALID_RUN_ID
        assert set(failure.model_dump(mode="json")) == {"format_identity", "outcome", "reason"}
