"""Runtime observation for one contextual baseline execution attempt."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.contextual_baseline_execution_attempt_set import (
    ContextualBaselineTaskExecutionAttempt,
    validate_canonical_contextual_baseline_execution_attempt,
)
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationFailure,
    ContextualBaselineInvocationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    OpenAiCompatibleRuntimeEvidence,
    RuntimeVersionUnavailableReason,
    TokenCountsUnavailableReason,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
    validate_canonical_openai_compatible_observation_evidence,
)


class ContextualBaselineRuntimeObservationFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1 = (
    ContextualBaselineRuntimeObservationFormatIdentity(
        name="canonical_contextual_baseline_runtime_observation", version=1
    )
)


class ContextualBaselineRuntimeObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineRuntimeObservationFormatIdentity
    source_attempt: InstanceOf[ContextualBaselineTaskExecutionAttempt]
    runtime_evidence: InstanceOf[OpenAiCompatibleRuntimeEvidence]
    elapsed_time_evidence: (
        InstanceOf[AvailableElapsedTimeEvidence] | InstanceOf[UnavailableElapsedTimeEvidence]
    )
    token_count_evidence: (
        InstanceOf[AvailableTokenCountEvidence] | InstanceOf[UnavailableTokenCountEvidence]
    )
    termination_evidence: (
        InstanceOf[AvailableTerminationEvidence] | InstanceOf[UnavailableTerminationEvidence]
    )

    @model_validator(mode="after")
    def validate_observation(self) -> ContextualBaselineRuntimeObservation:
        validate_canonical_contextual_baseline_runtime_observation(self)
        return self


def validate_canonical_contextual_baseline_runtime_observation(
    observation: ContextualBaselineRuntimeObservation,
) -> None:
    if observation.format_identity != CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1:
        raise ValueError("contextual runtime observation requires the supported identity")
    validate_canonical_contextual_baseline_execution_attempt(observation.source_attempt)
    validate_canonical_openai_compatible_observation_evidence(
        observation.runtime_evidence,
        observation.elapsed_time_evidence,
        observation.token_count_evidence,
        observation.termination_evidence,
    )
    result = observation.source_attempt.invocation_result
    succeeded = isinstance(result, ContextualBaselineInvocationSuccess)
    if succeeded:
        if not isinstance(observation.elapsed_time_evidence, AvailableElapsedTimeEvidence):
            raise ValueError("successful contextual attempts require available elapsed time")
        if not isinstance(observation.termination_evidence, AvailableTerminationEvidence):
            raise ValueError("successful contextual attempts require available termination")
    elif not isinstance(result, ContextualBaselineInvocationFailure):
        raise ValueError("contextual observation requires a boundary-crossing result")
    version = observation.runtime_evidence.version_evidence
    if (
        succeeded
        and isinstance(version, UnavailableRuntimeVersionEvidence)
        and (version.reason is RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT)
    ):
        raise ValueError("successful contextual attempts cannot use failed runtime evidence")
    tokens = observation.token_count_evidence
    if (
        succeeded
        and isinstance(tokens, UnavailableTokenCountEvidence)
        and (tokens.reason is TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT)
    ):
        raise ValueError("successful contextual attempts cannot use failed token evidence")
    if isinstance(tokens, AvailableTokenCountEvidence):
        maximum = result.source_run_specification.runner_configuration.generation.max_new_tokens
        if tokens.generated_token_count > maximum:
            raise ValueError("contextual generated token count exceeds the run bound")
