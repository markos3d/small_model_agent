from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.domain.user_prompt_only_runtime_observation import UserPromptOnlyRuntimeObservation
from smc.domain.user_prompt_only_trace import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
    UserPromptOnlyTrace,
    UserPromptOnlyTraceFormatIdentity,
)
from tests.unit.test_user_prompt_only_runtime_observation_set import _attempt_set, _observation


def _trace(index: int = 0, *, run_id: str = "suite-run-001") -> UserPromptOnlyTrace:
    attempt = _attempt_set().task_attempts[index]
    return UserPromptOnlyTrace(
        format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
        run_id=run_id,
        source_attempt=attempt,
        source_observation=_observation(attempt),
    )


def test_trace_derives_identity_and_preserves_complete_source_chain() -> None:
    trace = _trace()

    assert trace.trace_key == ("suite-run-001", trace.source_attempt.task_id)
    assert trace.task_id == trace.source_attempt.task_id
    assert trace.source_observation.source_attempt is trace.source_attempt
    assert trace.source_observation.runtime_evidence is trace.source_observation.runtime_evidence
    with pytest.raises(ValidationError):
        trace.run_id = "changed"


def test_trace_accepts_successful_and_sanitized_failed_attempts() -> None:
    success = _trace(0)
    failure = _trace(1)

    assert success.source_observation.source_attempt is success.source_attempt
    assert failure.source_observation.source_attempt is failure.source_attempt


def test_trace_rejects_disconnected_attempt_and_observation() -> None:
    attempt_set = _attempt_set()
    first, second = attempt_set.task_attempts
    observation = _observation(first)

    with pytest.raises(ValidationError, match="exact attempt/observation continuity"):
        UserPromptOnlyTrace(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
            run_id="suite-run-001",
            source_attempt=second,
            source_observation=observation,
        )

    disconnected = observation.model_copy(
        update={"source_attempt": observation.source_attempt.model_copy(deep=True)}
    )
    with pytest.raises(ValidationError, match="exact attempt/observation continuity"):
        UserPromptOnlyTrace(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
            run_id="suite-run-001",
            source_attempt=first,
            source_observation=disconnected,
        )


def test_trace_rejects_noncanonical_partial_and_unsupported_evidence() -> None:
    attempt = _attempt_set().task_attempts[0]
    observation = _observation(attempt)
    unsupported = UserPromptOnlyTraceFormatIdentity(
        name="canonical_user_prompt_only_trace",
        version=2,
    )

    with pytest.raises(ValidationError, match="supported format identity"):
        UserPromptOnlyTrace(
            format_identity=unsupported,
            run_id="suite-run-001",
            source_attempt=attempt,
            source_observation=observation,
        )
    with pytest.raises(ValidationError):
        UserPromptOnlyTrace(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
            run_id=" invalid",
            source_attempt=attempt,
            source_observation=observation,
        )
    with pytest.raises(ValidationError):
        UserPromptOnlyTrace.model_validate(
            {
                "format_identity": CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
                "run_id": "suite-run-001",
                "source_attempt": attempt,
            }
        )


def test_trace_revalidates_nested_observation_without_reconstructing_it() -> None:
    trace = _trace()
    bad_observation: UserPromptOnlyRuntimeObservation = trace.source_observation.model_copy(
        update={
            "format_identity": trace.source_observation.format_identity.model_copy(
                update={"version": 2}
            )
        }
    )

    with pytest.raises(ValidationError, match="runtime observation requires"):
        UserPromptOnlyTrace(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
            run_id=trace.run_id,
            source_attempt=trace.source_attempt,
            source_observation=bad_observation,
        )
