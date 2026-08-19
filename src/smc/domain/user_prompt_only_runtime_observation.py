"""Closed Phase 5 runtime observation for one user-prompt-only execution attempt."""

from __future__ import annotations

from enum import StrEnum
from re import fullmatch

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_execution_attempt_set import (
    UserPromptOnlyTaskExecutionAttempt,
    validate_canonical_user_prompt_only_execution_attempt,
)
from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationSuccess,
)

SIGNED_64_BIT_MAX = 9_223_372_036_854_775_807


class UserPromptOnlyRuntimeObservationFormatIdentity(BaseModel):
    """Stable name and version of the single-attempt runtime-observation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1 = UserPromptOnlyRuntimeObservationFormatIdentity(
    name="canonical_user_prompt_only_runtime_observation",
    version=1,
)


class EvidenceAvailability(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class OpenAiCompatibleApiProtocol(StrEnum):
    OPENAI_COMPATIBLE = "openai_compatible"


class ReportedRuntimeIdentity(StrEnum):
    VLLM = "vllm"


class RuntimeVersionUnavailableReason(StrEnum):
    UNAVAILABLE_FROM_API = "unavailable_from_api"
    UNAVAILABLE_DUE_TO_FAILED_ATTEMPT = "unavailable_due_to_failed_attempt"


class AvailableRuntimeVersionEvidence(BaseModel):
    """Exact version and opaque fingerprint reported by a vLLM completion response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    runtime_version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$", strict=True)
    system_fingerprint: str = Field(
        pattern=r"^vllm-[0-9]+\.[0-9]+\.[0-9]+-[0-9a-f]{7,40}$",
        strict=True,
    )

    @model_validator(mode="after")
    def validate_available_version(self) -> AvailableRuntimeVersionEvidence:
        _validate_available_runtime_version(self)
        return self


class UnavailableRuntimeVersionEvidence(BaseModel):
    """Closed reason that runtime-version evidence could not be observed."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    reason: RuntimeVersionUnavailableReason

    @model_validator(mode="after")
    def validate_unavailable_version(self) -> UnavailableRuntimeVersionEvidence:
        _validate_unavailable_runtime_version(self)
        return self


type RuntimeVersionEvidence = AvailableRuntimeVersionEvidence | UnavailableRuntimeVersionEvidence


class OpenAiCompatibleRuntimeEvidence(BaseModel):
    """Explicit API-observable runtime evidence, without an inferred provider identity."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    api_protocol: OpenAiCompatibleApiProtocol
    reported_runtime_identity: ReportedRuntimeIdentity
    version_evidence: (
        InstanceOf[AvailableRuntimeVersionEvidence] | InstanceOf[UnavailableRuntimeVersionEvidence]
    )

    @model_validator(mode="after")
    def validate_runtime(self) -> OpenAiCompatibleRuntimeEvidence:
        _validate_runtime(self)
        return self


class ElapsedTimeUnavailableReason(StrEnum):
    UNAVAILABLE_DUE_TO_FAILED_ATTEMPT = "unavailable_due_to_failed_attempt"


class ElapsedTimeClockSemantics(StrEnum):
    CALLER_OBSERVED_MONOTONIC = "caller_observed_monotonic"


class ElapsedTimeUnit(StrEnum):
    MILLISECONDS = "milliseconds"


class AvailableElapsedTimeEvidence(BaseModel):
    """Caller-observed monotonic runner duration, already measured in milliseconds."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    clock_semantics: ElapsedTimeClockSemantics
    unit: ElapsedTimeUnit
    elapsed_time_ms: int = Field(ge=0, le=SIGNED_64_BIT_MAX, strict=True)

    @model_validator(mode="after")
    def validate_available_elapsed_time(self) -> AvailableElapsedTimeEvidence:
        _validate_available_elapsed_time(self)
        return self


class UnavailableElapsedTimeEvidence(BaseModel):
    """Closed reason that monotonic runner duration was not available."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    reason: ElapsedTimeUnavailableReason

    @model_validator(mode="after")
    def validate_unavailable_elapsed_time(self) -> UnavailableElapsedTimeEvidence:
        _validate_unavailable_elapsed_time(self)
        return self


type ElapsedTimeEvidence = AvailableElapsedTimeEvidence | UnavailableElapsedTimeEvidence


class TokenCountSource(StrEnum):
    OPENAI_COMPATIBLE_API_USAGE = "openai_compatible_api_usage"


class TokenizerIdentityEvidence(StrEnum):
    UNAVAILABLE_FROM_API = "unavailable_from_api"


class TokenCountsUnavailableReason(StrEnum):
    UNAVAILABLE_FROM_API = "unavailable_from_api"
    UNAVAILABLE_DUE_TO_FAILED_ATTEMPT = "unavailable_due_to_failed_attempt"


class AvailableTokenCountEvidence(BaseModel):
    """Complete internally consistent token counts reported by API usage evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    source: TokenCountSource
    tokenizer_identity: TokenizerIdentityEvidence
    prompt_token_count: int = Field(ge=0, le=SIGNED_64_BIT_MAX, strict=True)
    generated_token_count: int = Field(ge=0, le=SIGNED_64_BIT_MAX, strict=True)
    total_token_count: int = Field(ge=0, le=SIGNED_64_BIT_MAX, strict=True)

    @model_validator(mode="after")
    def validate_available_counts(self) -> AvailableTokenCountEvidence:
        _validate_available_token_counts(self)
        return self


class UnavailableTokenCountEvidence(BaseModel):
    """Closed reason that complete API usage token counts were not available."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    tokenizer_identity: TokenizerIdentityEvidence
    reason: TokenCountsUnavailableReason

    @model_validator(mode="after")
    def validate_unavailable_counts(self) -> UnavailableTokenCountEvidence:
        _validate_unavailable_token_counts(self)
        return self


type TokenCountEvidence = AvailableTokenCountEvidence | UnavailableTokenCountEvidence


class FinishReason(StrEnum):
    STOP = "stop"
    LENGTH = "length"


class TerminationUnavailableReason(StrEnum):
    UNAVAILABLE_DUE_TO_FAILED_ATTEMPT = "unavailable_due_to_failed_attempt"


class AvailableTerminationEvidence(BaseModel):
    """Closed API finish reason with explicitly absent additional stop detail."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    finish_reason: FinishReason
    stop_reason: None

    @model_validator(mode="after")
    def validate_available_termination(self) -> AvailableTerminationEvidence:
        _validate_available_termination(self)
        return self


class UnavailableTerminationEvidence(BaseModel):
    """Closed reason that API termination evidence was not available."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    availability: EvidenceAvailability
    reason: TerminationUnavailableReason

    @model_validator(mode="after")
    def validate_unavailable_termination(self) -> UnavailableTerminationEvidence:
        _validate_unavailable_termination(self)
        return self


type TerminationEvidence = AvailableTerminationEvidence | UnavailableTerminationEvidence


def validate_canonical_openai_compatible_observation_evidence(
    runtime: OpenAiCompatibleRuntimeEvidence,
    elapsed: ElapsedTimeEvidence,
    tokens: TokenCountEvidence,
    termination: TerminationEvidence,
) -> None:
    """Validate the neutral four-part evidence shared by additive runtime lineages."""

    _validate_runtime(runtime)
    if isinstance(elapsed, AvailableElapsedTimeEvidence):
        _validate_available_elapsed_time(elapsed)
    else:
        _validate_unavailable_elapsed_time(elapsed)
    if isinstance(tokens, AvailableTokenCountEvidence):
        _validate_available_token_counts(tokens)
    else:
        _validate_unavailable_token_counts(tokens)
    if isinstance(termination, AvailableTerminationEvidence):
        _validate_available_termination(termination)
    else:
        _validate_unavailable_termination(termination)


def _validate_available_runtime_version(evidence: AvailableRuntimeVersionEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.AVAILABLE:
        raise ValueError("available runtime-version evidence requires available status")
    if (
        not isinstance(evidence.runtime_version, str)
        or fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", evidence.runtime_version) is None
    ):
        raise ValueError("runtime version must be a canonical semantic version")
    if (
        not isinstance(evidence.system_fingerprint, str)
        or fullmatch(
            r"vllm-[0-9]+\.[0-9]+\.[0-9]+-[0-9a-f]{7,40}",
            evidence.system_fingerprint,
        )
        is None
    ):
        raise ValueError("system fingerprint must be canonical vLLM evidence")
    if not evidence.system_fingerprint.startswith(f"vllm-{evidence.runtime_version}-"):
        raise ValueError("runtime version must match the complete system fingerprint")


def _validate_unavailable_runtime_version(evidence: UnavailableRuntimeVersionEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.UNAVAILABLE:
        raise ValueError("unavailable runtime-version evidence requires unavailable status")
    if not isinstance(evidence.reason, RuntimeVersionUnavailableReason):
        raise ValueError("runtime-version unavailability requires a closed reason")


def _validate_runtime(evidence: OpenAiCompatibleRuntimeEvidence) -> None:
    if evidence.api_protocol is not OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE:
        raise ValueError("runtime evidence requires the OpenAI-compatible API protocol")
    if evidence.reported_runtime_identity is not ReportedRuntimeIdentity.VLLM:
        raise ValueError("runtime evidence requires the API-reported vLLM identity")
    if isinstance(evidence.version_evidence, AvailableRuntimeVersionEvidence):
        _validate_available_runtime_version(evidence.version_evidence)
    else:
        _validate_unavailable_runtime_version(evidence.version_evidence)


def _validate_available_elapsed_time(evidence: AvailableElapsedTimeEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.AVAILABLE:
        raise ValueError("available elapsed-time evidence requires available status")
    if evidence.clock_semantics is not ElapsedTimeClockSemantics.CALLER_OBSERVED_MONOTONIC:
        raise ValueError("elapsed time requires caller-observed monotonic clock semantics")
    if evidence.unit is not ElapsedTimeUnit.MILLISECONDS:
        raise ValueError("elapsed time requires milliseconds")
    if (
        type(evidence.elapsed_time_ms) is not int
        or evidence.elapsed_time_ms < 0
        or evidence.elapsed_time_ms > SIGNED_64_BIT_MAX
    ):
        raise ValueError("elapsed time must be a non-negative signed 64-bit integer")


def _validate_unavailable_elapsed_time(evidence: UnavailableElapsedTimeEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.UNAVAILABLE:
        raise ValueError("unavailable elapsed-time evidence requires unavailable status")
    if evidence.reason is not ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT:
        raise ValueError("elapsed-time unavailability requires the closed failure reason")


def _validate_available_token_counts(evidence: AvailableTokenCountEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.AVAILABLE:
        raise ValueError("available token-count evidence requires available status")
    if evidence.source is not TokenCountSource.OPENAI_COMPATIBLE_API_USAGE:
        raise ValueError("token counts require OpenAI-compatible API usage evidence")
    if evidence.tokenizer_identity is not TokenizerIdentityEvidence.UNAVAILABLE_FROM_API:
        raise ValueError("tokenizer identity must remain unavailable from the API")
    counts = (
        evidence.prompt_token_count,
        evidence.generated_token_count,
        evidence.total_token_count,
    )
    if any(type(count) is not int or count < 0 or count > SIGNED_64_BIT_MAX for count in counts):
        raise ValueError("token counts must be non-negative signed 64-bit integers")
    if evidence.total_token_count != evidence.prompt_token_count + evidence.generated_token_count:
        raise ValueError("total token count must equal prompt plus generated token counts")


def _validate_unavailable_token_counts(evidence: UnavailableTokenCountEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.UNAVAILABLE:
        raise ValueError("unavailable token-count evidence requires unavailable status")
    if evidence.tokenizer_identity is not TokenizerIdentityEvidence.UNAVAILABLE_FROM_API:
        raise ValueError("tokenizer identity must remain unavailable from the API")
    if not isinstance(evidence.reason, TokenCountsUnavailableReason):
        raise ValueError("token-count unavailability requires a closed reason")


def _validate_available_termination(evidence: AvailableTerminationEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.AVAILABLE:
        raise ValueError("available termination evidence requires available status")
    if not isinstance(evidence.finish_reason, FinishReason):
        raise ValueError("termination evidence requires a closed finish reason")
    if evidence.stop_reason is not None:
        raise ValueError("version 1 requires explicitly absent additional stop detail")


def _validate_unavailable_termination(evidence: UnavailableTerminationEvidence) -> None:
    if evidence.availability is not EvidenceAvailability.UNAVAILABLE:
        raise ValueError("unavailable termination evidence requires unavailable status")
    if evidence.reason is not TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT:
        raise ValueError("termination unavailability requires the closed failure reason")


class UserPromptOnlyRuntimeObservation(BaseModel):
    """One immutable observation over one unchanged already-created execution attempt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyRuntimeObservationFormatIdentity
    source_attempt: InstanceOf[UserPromptOnlyTaskExecutionAttempt]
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
    def validate_observation(self) -> UserPromptOnlyRuntimeObservation:
        validate_canonical_user_prompt_only_runtime_observation(self)
        return self

    def _validate_unavailable_reasons(self, succeeded: bool) -> None:
        version_evidence = self.runtime_evidence.version_evidence
        if isinstance(version_evidence, UnavailableRuntimeVersionEvidence) and (
            succeeded
            and version_evidence.reason
            is RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
        ):
            raise ValueError("successful attempts cannot use failed-attempt runtime evidence")
        if isinstance(self.token_count_evidence, UnavailableTokenCountEvidence) and (
            succeeded
            and self.token_count_evidence.reason
            is TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
        ):
            raise ValueError("successful attempts cannot use failed-attempt token evidence")


def validate_canonical_user_prompt_only_runtime_observation(
    observation: UserPromptOnlyRuntimeObservation,
) -> None:
    """Fail closed unless one observation retains complete canonical attempt evidence."""

    if observation.format_identity != CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1:
        raise ValueError("runtime observation requires the supported format identity")

    validate_canonical_user_prompt_only_execution_attempt(observation.source_attempt)
    _validate_runtime(observation.runtime_evidence)
    if isinstance(observation.elapsed_time_evidence, AvailableElapsedTimeEvidence):
        _validate_available_elapsed_time(observation.elapsed_time_evidence)
    else:
        _validate_unavailable_elapsed_time(observation.elapsed_time_evidence)
    if isinstance(observation.token_count_evidence, AvailableTokenCountEvidence):
        _validate_available_token_counts(observation.token_count_evidence)
    else:
        _validate_unavailable_token_counts(observation.token_count_evidence)
    if isinstance(observation.termination_evidence, AvailableTerminationEvidence):
        _validate_available_termination(observation.termination_evidence)
    else:
        _validate_unavailable_termination(observation.termination_evidence)

    invocation_result = observation.source_attempt.invocation_result
    succeeded = isinstance(invocation_result, UserPromptOnlyInvocationSuccess)
    if succeeded:
        if not isinstance(observation.elapsed_time_evidence, AvailableElapsedTimeEvidence):
            raise ValueError("successful attempts require available elapsed-time evidence")
        if not isinstance(observation.termination_evidence, AvailableTerminationEvidence):
            raise ValueError("successful attempts require available termination evidence")
    elif not isinstance(invocation_result, UserPromptOnlyInvocationFailure):
        raise ValueError("runtime observation requires a boundary-crossing attempt outcome")

    observation._validate_unavailable_reasons(succeeded)
    if isinstance(observation.token_count_evidence, AvailableTokenCountEvidence):
        runner_configuration = invocation_result.source_run_specification.runner_configuration
        max_new_tokens = runner_configuration.generation.max_new_tokens
        if observation.token_count_evidence.generated_token_count > max_new_tokens:
            raise ValueError("generated token count exceeds the canonical run bound")
