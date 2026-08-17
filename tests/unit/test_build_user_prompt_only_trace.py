from __future__ import annotations

from smc.application.build_user_prompt_only_trace import DeterministicUserPromptOnlyTraceBuilder
from smc.domain.user_prompt_only_trace import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
    UserPromptOnlyTrace,
)
from smc.domain.user_prompt_only_trace_construction import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
    UserPromptOnlyTraceConstructionFailure,
    UserPromptOnlyTraceConstructionFailureReason,
    UserPromptOnlyTraceConstructionOutcome,
)
from tests.unit.test_user_prompt_only_runtime_observation_set import _attempt_set, _observation


def test_builder_creates_one_identity_preserving_trace_per_supplied_run_id() -> None:
    attempt = _attempt_set().task_attempts[0]
    observation = _observation(attempt)
    builder = DeterministicUserPromptOnlyTraceBuilder()

    trace = builder.build("suite-run-001", attempt, observation)

    assert isinstance(trace, UserPromptOnlyTrace)
    assert trace.format_identity == CANONICAL_USER_PROMPT_ONLY_TRACE_V1
    assert trace.run_id == "suite-run-001"
    assert trace.task_id == attempt.task_id
    assert trace.trace_key == ("suite-run-001", attempt.task_id)
    assert trace.source_attempt is attempt
    assert trace.source_observation is observation
    assert trace.source_observation.source_attempt is attempt
    assert trace.source_observation.runtime_evidence is observation.runtime_evidence
    assert trace.source_attempt.invocation_result is attempt.invocation_result


def test_builder_supports_successful_and_sanitized_failed_attempts() -> None:
    attempt_set = _attempt_set()
    builder = DeterministicUserPromptOnlyTraceBuilder()

    for attempt in attempt_set.task_attempts:
        observation = _observation(attempt)
        trace = builder.build("suite-run-001", attempt, observation)
        assert isinstance(trace, UserPromptOnlyTrace)
        assert trace.source_attempt is attempt
        assert trace.source_observation is observation


def test_builder_fails_closed_on_disconnected_observation() -> None:
    first, second = _attempt_set().task_attempts
    observation = _observation(first)
    builder = DeterministicUserPromptOnlyTraceBuilder()

    mismatched = builder.build("suite-run-001", second, observation)
    disconnected = builder.build(
        "suite-run-001",
        first,
        observation.model_copy(update={"source_attempt": first.model_copy(deep=True)}),
    )

    for failure in (mismatched, disconnected):
        assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)
        assert failure.format_identity == CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1
        assert failure.outcome is UserPromptOnlyTraceConstructionOutcome.FAILED
        assert failure.reason is (
            UserPromptOnlyTraceConstructionFailureReason.DISCONNECTED_OBSERVATION
        )


def test_builder_fails_closed_on_noncanonical_source_evidence() -> None:
    attempt = _attempt_set().task_attempts[0]
    observation = _observation(attempt)
    builder = DeterministicUserPromptOnlyTraceBuilder()

    noncanonical_attempt = attempt.model_copy(
        update={
            "invocation_result": attempt.invocation_result.model_copy(
                update={
                    "format_identity": attempt.invocation_result.format_identity.model_copy(
                        update={"version": 2}
                    )
                }
            )
        }
    )
    noncanonical_observation = observation.model_copy(
        update={"format_identity": observation.format_identity.model_copy(update={"version": 2})}
    )

    bad_attempt = builder.build("suite-run-001", noncanonical_attempt, observation)
    bad_observation = builder.build("suite-run-001", attempt, noncanonical_observation)

    for failure in (bad_attempt, bad_observation):
        assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)
        assert failure.reason is (
            UserPromptOnlyTraceConstructionFailureReason.NONCANONICAL_SOURCE_EVIDENCE
        )


def test_builder_fails_closed_on_invalid_run_id_without_exception_text() -> None:
    attempt = _attempt_set().task_attempts[0]
    observation = _observation(attempt)
    builder = DeterministicUserPromptOnlyTraceBuilder()

    for run_id in ("", " invalid", ".hidden", "run id"):
        failure = builder.build(run_id, attempt, observation)
        assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)
        assert failure.reason is UserPromptOnlyTraceConstructionFailureReason.INVALID_RUN_ID
        assert set(failure.model_dump(mode="json")) == {"format_identity", "outcome", "reason"}
        assert "validation" not in failure.model_dump_json().lower()
