from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttemptSet,
    UserPromptOnlyTaskExecutionAttempt,
)
from smc.domain.user_prompt_only_invocation_result import UserPromptOnlyInvocationSuccess
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    AvailableElapsedTimeEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeUnavailableReason,
    EvidenceAvailability,
    RuntimeVersionUnavailableReason,
    TerminationUnavailableReason,
    TokenCountsUnavailableReason,
    TokenizerIdentityEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
    UserPromptOnlyRuntimeObservation,
    UserPromptOnlyRuntimeObservationFormatIdentity,
)
from smc.domain.user_prompt_only_runtime_observation_set import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
    UserPromptOnlyRuntimeObservationSet,
    UserPromptOnlyRuntimeObservationSetFormatIdentity,
)
from tests.unit.test_user_prompt_only_execution_attempt_set import _attempts, _binding
from tests.unit.test_user_prompt_only_runtime_observation import (
    _elapsed,
    _runtime,
    _termination,
    _tokens,
)


def _attempt_set() -> UserPromptOnlyExecutionAttemptSet:
    suite, success, failure = _attempts()
    return UserPromptOnlyExecutionAttemptSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
        source_suite=suite,
        task_attempts=(_binding(success), _binding(failure)),
    )


def _observation(attempt: UserPromptOnlyTaskExecutionAttempt) -> UserPromptOnlyRuntimeObservation:
    if isinstance(attempt.invocation_result, UserPromptOnlyInvocationSuccess):
        return UserPromptOnlyRuntimeObservation(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
            source_attempt=attempt,
            runtime_evidence=_runtime(),
            elapsed_time_evidence=_elapsed(),
            token_count_evidence=_tokens(),
            termination_evidence=_termination(),
        )
    runtime = _runtime().model_copy(
        update={
            "version_evidence": UnavailableRuntimeVersionEvidence(
                availability=EvidenceAvailability.UNAVAILABLE,
                reason=RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
            )
        }
    )
    return UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=runtime,
        elapsed_time_evidence=UnavailableElapsedTimeEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
        token_count_evidence=UnavailableTokenCountEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
            reason=TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
        termination_evidence=UnavailableTerminationEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
    )


def test_set_preserves_observations_and_attempts_in_canonical_attempt_order() -> None:
    attempt_set = _attempt_set()
    first, second = attempt_set.task_attempts
    first_observation = _observation(first)
    second_observation = _observation(second)

    observation_set = UserPromptOnlyRuntimeObservationSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
        source_attempt_set=attempt_set,
        observations=(second_observation, first_observation),
    )

    assert observation_set.source_attempt_set is attempt_set
    assert observation_set.observations == (first_observation, second_observation)
    assert observation_set.observations[0] is first_observation
    assert observation_set.observations[1] is second_observation
    for attempt, observation in zip(
        attempt_set.task_attempts, observation_set.observations, strict=True
    ):
        assert observation.source_attempt is attempt
        assert observation.runtime_evidence is (
            first_observation.runtime_evidence
            if observation is first_observation
            else second_observation.runtime_evidence
        )
        run_specification = attempt.invocation_result.source_run_specification
        task = run_specification.source_preparation.source_preparation.selected_task
        assert task is attempt_set.source_suite.tasks[attempt_set.task_attempts.index(attempt)]
    with pytest.raises(ValidationError):
        observation_set.observations = ()


def test_set_rejects_duplicate_missing_and_unknown_observations() -> None:
    attempt_set = _attempt_set()
    first = _observation(attempt_set.task_attempts[0])
    second = _observation(attempt_set.task_attempts[1])

    with pytest.raises(ValidationError, match="task IDs must be unique"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(first, first.model_copy()),
        )
    with pytest.raises(ValidationError, match="missing execution-attempt task IDs"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(first,),
        )
    unknown_attempt = second.source_attempt.model_copy(update={"task_id": "unknown-task"})
    unknown = second.model_copy(update={"source_attempt": unknown_attempt})
    with pytest.raises(ValidationError, match="unknown task IDs"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(first, unknown),
        )


def test_set_rejects_mismatched_disconnected_and_noncanonical_evidence() -> None:
    attempt_set = _attempt_set()
    first = _observation(attempt_set.task_attempts[0])
    second = _observation(attempt_set.task_attempts[1])

    mismatched_attempt = first.source_attempt.model_copy(
        update={"invocation_result": second.source_attempt.invocation_result}
    )
    mismatched = first.model_copy(update={"source_attempt": mismatched_attempt})
    with pytest.raises(ValidationError, match="preserve its matching supplied suite task"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(mismatched, second),
        )

    disconnected = first.model_copy(
        update={"source_attempt": first.source_attempt.model_copy(deep=True)}
    )
    with pytest.raises(ValidationError, match="matching supplied execution attempt"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(disconnected, second),
        )

    noncanonical = first.model_copy(
        update={
            "format_identity": UserPromptOnlyRuntimeObservationFormatIdentity(
                name="canonical_user_prompt_only_runtime_observation",
                version=2,
            )
        }
    )
    with pytest.raises(ValidationError, match="runtime observation requires"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(noncanonical, second),
        )

    disconnected_attempt_set = attempt_set.model_copy(deep=True)
    with pytest.raises(ValidationError, match="matching supplied execution attempt"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=disconnected_attempt_set,
            observations=(first, second),
        )


def test_set_rejects_noncanonical_source_set_and_unsupported_set_identity() -> None:
    attempt_set = _attempt_set()
    observations = tuple(_observation(attempt) for attempt in attempt_set.task_attempts)
    noncanonical_attempt_set = attempt_set.model_copy(
        update={
            "task_attempts": tuple(reversed(attempt_set.task_attempts)),
        }
    )
    with pytest.raises(ValidationError, match="canonical execution attempt set"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=noncanonical_attempt_set,
            observations=observations,
        )

    with pytest.raises(ValidationError, match="supported format identity"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=UserPromptOnlyRuntimeObservationSetFormatIdentity(
                name="canonical_user_prompt_only_runtime_observation_set",
                version=2,
            ),
            source_attempt_set=attempt_set,
            observations=observations,
        )


def test_set_revalidates_nested_evidence_without_reconstructing_it() -> None:
    attempt_set = _attempt_set()
    first = _observation(attempt_set.task_attempts[0])
    second = _observation(attempt_set.task_attempts[1])
    tokens = first.token_count_evidence
    assert isinstance(tokens, AvailableTokenCountEvidence)
    bad_tokens = tokens.model_copy(update={"total_token_count": tokens.total_token_count + 1})
    bad_observation = first.model_copy(update={"token_count_evidence": bad_tokens})

    with pytest.raises(ValidationError, match="prompt plus generated"):
        UserPromptOnlyRuntimeObservationSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempt_set,
            observations=(bad_observation, second),
        )

    assert isinstance(first.elapsed_time_evidence, AvailableElapsedTimeEvidence)
    assert isinstance(first.termination_evidence, AvailableTerminationEvidence)
