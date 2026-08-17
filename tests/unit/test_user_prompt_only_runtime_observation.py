from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.domain.user_prompt_only_execution_attempt_set import UserPromptOnlyTaskExecutionAttempt
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeClockSemantics,
    ElapsedTimeUnavailableReason,
    ElapsedTimeUnit,
    EvidenceAvailability,
    FinishReason,
    OpenAiCompatibleApiProtocol,
    OpenAiCompatibleRuntimeEvidence,
    ReportedRuntimeIdentity,
    RuntimeVersionUnavailableReason,
    TerminationUnavailableReason,
    TokenCountSource,
    TokenCountsUnavailableReason,
    TokenizerIdentityEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
    UserPromptOnlyRuntimeObservation,
    UserPromptOnlyRuntimeObservationFormatIdentity,
)
from tests.unit.test_user_prompt_only_execution_attempt_set import _attempts, _binding


def _runtime() -> OpenAiCompatibleRuntimeEvidence:
    version = AvailableRuntimeVersionEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        runtime_version="0.23.0",
        system_fingerprint="vllm-0.23.0-094eac01",
    )
    return OpenAiCompatibleRuntimeEvidence(
        api_protocol=OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE,
        reported_runtime_identity=ReportedRuntimeIdentity.VLLM,
        version_evidence=version,
    )


def _elapsed() -> AvailableElapsedTimeEvidence:
    return AvailableElapsedTimeEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        clock_semantics=ElapsedTimeClockSemantics.CALLER_OBSERVED_MONOTONIC,
        unit=ElapsedTimeUnit.MILLISECONDS,
        elapsed_time_ms=22_000,
    )


def _tokens() -> AvailableTokenCountEvidence:
    return AvailableTokenCountEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        source=TokenCountSource.OPENAI_COMPATIBLE_API_USAGE,
        tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
        prompt_token_count=18,
        generated_token_count=200,
        total_token_count=218,
    )


def _termination() -> AvailableTerminationEvidence:
    return AvailableTerminationEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        finish_reason=FinishReason.LENGTH,
        stop_reason=None,
    )


def _success_observation() -> UserPromptOnlyRuntimeObservation:
    _, success, _ = _attempts()
    return UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=_binding(success),
        runtime_evidence=_runtime(),
        elapsed_time_evidence=_elapsed(),
        token_count_evidence=_tokens(),
        termination_evidence=_termination(),
    )


def _replace_observation(
    observation: UserPromptOnlyRuntimeObservation,
    **updates: object,
) -> UserPromptOnlyRuntimeObservation:
    values: dict[str, object] = {
        "format_identity": observation.format_identity,
        "source_attempt": observation.source_attempt,
        "runtime_evidence": observation.runtime_evidence,
        "elapsed_time_evidence": observation.elapsed_time_evidence,
        "token_count_evidence": observation.token_count_evidence,
        "termination_evidence": observation.termination_evidence,
    }
    values.update(updates)
    return UserPromptOnlyRuntimeObservation(**values)  # type: ignore[arg-type]


def test_success_observation_is_immutable_and_preserves_all_explicit_evidence() -> None:
    _, success, _ = _attempts()
    attempt = _binding(success)
    runtime = _runtime()
    elapsed = _elapsed()
    tokens = _tokens()
    termination = _termination()

    observation = UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=runtime,
        elapsed_time_evidence=elapsed,
        token_count_evidence=tokens,
        termination_evidence=termination,
    )

    assert observation.source_attempt is attempt
    assert observation.source_attempt.invocation_result is success
    assert observation.runtime_evidence is runtime
    assert observation.runtime_evidence.version_evidence is runtime.version_evidence
    assert observation.elapsed_time_evidence is elapsed
    assert observation.token_count_evidence is tokens
    assert observation.termination_evidence is termination
    assert tokens.total_token_count == tokens.prompt_token_count + tokens.generated_token_count
    with pytest.raises(ValidationError):
        observation.elapsed_time_evidence = elapsed.model_copy(update={"elapsed_time_ms": 1})


def test_failure_observation_accepts_only_explicit_closed_unavailable_evidence() -> None:
    _, _, failure = _attempts()
    version = UnavailableRuntimeVersionEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        reason=RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
    )
    runtime = OpenAiCompatibleRuntimeEvidence(
        api_protocol=OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE,
        reported_runtime_identity=ReportedRuntimeIdentity.VLLM,
        version_evidence=version,
    )
    elapsed = UnavailableElapsedTimeEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        reason=ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
    )
    tokens = UnavailableTokenCountEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
        reason=TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
    )
    termination = UnavailableTerminationEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        reason=TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
    )

    observation = UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=_binding(failure),
        runtime_evidence=runtime,
        elapsed_time_evidence=elapsed,
        token_count_evidence=tokens,
        termination_evidence=termination,
    )

    assert observation.source_attempt.invocation_result is failure
    assert observation.runtime_evidence.version_evidence is version
    assert observation.elapsed_time_evidence is elapsed
    assert observation.token_count_evidence is tokens
    assert observation.termination_evidence is termination


def test_success_requires_elapsed_and_termination_but_allows_api_usage_absence() -> None:
    observation = _success_observation()
    unavailable_elapsed = UnavailableElapsedTimeEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        reason=ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
    )
    unavailable_tokens = UnavailableTokenCountEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
        reason=TokenCountsUnavailableReason.UNAVAILABLE_FROM_API,
    )
    unavailable_termination = UnavailableTerminationEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        reason=TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
    )

    with pytest.raises(ValidationError, match="available elapsed-time"):
        _replace_observation(observation, elapsed_time_evidence=unavailable_elapsed)
    with pytest.raises(ValidationError, match="available termination"):
        _replace_observation(observation, termination_evidence=unavailable_termination)

    validated = _replace_observation(observation, token_count_evidence=unavailable_tokens)
    assert validated.token_count_evidence is unavailable_tokens


def test_evidence_rejects_inconsistent_counts_versions_bounds_and_stop_values() -> None:
    with pytest.raises(ValidationError, match="prompt plus generated"):
        AvailableTokenCountEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            source=TokenCountSource.OPENAI_COMPATIBLE_API_USAGE,
            tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
            prompt_token_count=18,
            generated_token_count=200,
            total_token_count=219,
        )

    with pytest.raises(ValidationError):
        AvailableTokenCountEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            source=TokenCountSource.OPENAI_COMPATIBLE_API_USAGE,
            tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
            prompt_token_count=True,
            generated_token_count=1,
            total_token_count=2,
        )
    with pytest.raises(ValidationError):
        AvailableElapsedTimeEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            clock_semantics=ElapsedTimeClockSemantics.CALLER_OBSERVED_MONOTONIC,
            unit=ElapsedTimeUnit.MILLISECONDS,
            elapsed_time_ms=-1,
        )
    with pytest.raises(ValidationError, match="must match"):
        AvailableRuntimeVersionEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            runtime_version="0.23.1",
            system_fingerprint="vllm-0.23.0-094eac01",
        )
    with pytest.raises(ValidationError):
        AvailableTerminationEvidence.model_validate(
            {"availability": "available", "finish_reason": "tool_calls", "stop_reason": None}
        )
    with pytest.raises(ValidationError):
        AvailableTerminationEvidence.model_validate(
            {"availability": "available", "finish_reason": "stop", "stop_reason": 151645}
        )


def test_observation_rejects_excess_generation_noncanonical_sources_and_extra_fields() -> None:
    observation = _success_observation()
    excessive_tokens = _tokens().model_copy(
        update={"generated_token_count": 32_769, "total_token_count": 32_787}
    )
    with pytest.raises(ValidationError, match="canonical run bound"):
        _replace_observation(observation, token_count_evidence=excessive_tokens)

    inconsistent_tokens = _tokens().model_copy(update={"total_token_count": 219})
    with pytest.raises(ValidationError, match="prompt plus generated"):
        _replace_observation(observation, token_count_evidence=inconsistent_tokens)

    inconsistent_runtime_version = _runtime().version_evidence.model_copy(
        update={"runtime_version": "0.23.1"}
    )
    inconsistent_runtime = _runtime().model_copy(
        update={"version_evidence": inconsistent_runtime_version}
    )
    with pytest.raises(ValidationError, match="must match"):
        _replace_observation(observation, runtime_evidence=inconsistent_runtime)

    noncanonical_elapsed = _elapsed().model_copy(update={"elapsed_time_ms": -1})
    with pytest.raises(ValidationError, match="signed 64-bit"):
        _replace_observation(observation, elapsed_time_evidence=noncanonical_elapsed)

    noncanonical_termination = _termination().model_copy(update={"stop_reason": 151645})
    with pytest.raises(ValidationError, match="absent additional stop detail"):
        _replace_observation(observation, termination_evidence=noncanonical_termination)

    invocation_result = observation.source_attempt.invocation_result
    assert isinstance(invocation_result, UserPromptOnlyInvocationSuccess)
    failure = UserPromptOnlyInvocationFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
        outcome=UserPromptOnlyInvocationOutcome.FAILED,
        reason=UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION,
        source_run_specification=invocation_result.source_run_specification,
    )
    disconnected = UserPromptOnlyTaskExecutionAttempt(
        task_id=observation.source_attempt.task_id,
        invocation_result=failure,
    )
    wrong_suite = failure.source_run_specification.source_preparation.source_preparation
    wrong_suite = wrong_suite.model_copy(
        update={"selected_task": wrong_suite.selected_task.model_copy(deep=True)}
    )
    baseline_preparation = failure.source_run_specification.source_preparation
    disconnected_result = failure.model_copy(
        update={
            "source_run_specification": failure.source_run_specification.model_copy(
                update={
                    "source_preparation": baseline_preparation.model_copy(
                        update={"source_preparation": wrong_suite}
                    )
                }
            )
        }
    )
    disconnected = disconnected.model_copy(update={"invocation_result": disconnected_result})
    with pytest.raises(ValidationError, match="preserve its matching supplied suite task"):
        _replace_observation(observation, source_attempt=disconnected)

    with pytest.raises(ValidationError, match="supported format identity"):
        _replace_observation(
            observation,
            format_identity=UserPromptOnlyRuntimeObservationFormatIdentity(
                name="canonical_user_prompt_only_runtime_observation",
                version=2,
            ),
        )
    with pytest.raises(ValidationError):
        UserPromptOnlyRuntimeObservation.model_validate(
            {**observation.model_dump(), "unknown": "rejected"}
        )
