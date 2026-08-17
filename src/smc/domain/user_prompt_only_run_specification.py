"""Closed Phase 5 contract for one user-prompt-only model run specification."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationSuccess,
)


class UserPromptOnlyRunSpecificationFormatIdentity(BaseModel):
    """Stable name and version of the user-prompt-only run specification."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1 = UserPromptOnlyRunSpecificationFormatIdentity(
    name="canonical_user_prompt_only_run_specification",
    version=1,
)


class ModelCheckpointIdentity(BaseModel):
    """A model repository and one immutable Git revision containing its weights."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    repository_id: str = Field(pattern=r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$", strict=True)
    revision: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)


QWEN38_27B_NVFP4_CHECKPOINT = ModelCheckpointIdentity(
    repository_id="unsloth/Qwen3.8-27B-NVFP4",
    revision="7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108",
)


class DeterministicGenerationStrategy(StrEnum):
    GREEDY = "greedy"


class DeterministicGenerationConfiguration(BaseModel):
    """Adapter-independent generation choices required by the future invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy: DeterministicGenerationStrategy
    max_new_tokens: int = Field(gt=0, strict=True)
    enable_thinking: bool = Field(strict=True)


QWEN38_27B_NVFP4_DETERMINISTIC_GENERATION = DeterministicGenerationConfiguration(
    strategy=DeterministicGenerationStrategy.GREEDY,
    max_new_tokens=32_768,
    enable_thinking=True,
)


class UserPromptOnlyExecutableRunnerConfiguration(BaseModel):
    """The minimum closed configuration for a future deterministic invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model_checkpoint: ModelCheckpointIdentity
    generation: DeterministicGenerationConfiguration


QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION = (
    UserPromptOnlyExecutableRunnerConfiguration(
        model_checkpoint=QWEN38_27B_NVFP4_CHECKPOINT,
        generation=QWEN38_27B_NVFP4_DETERMINISTIC_GENERATION,
    )
)


class InvocationMessageRole(StrEnum):
    USER = "user"


class InvocationMessage(BaseModel):
    """One exact text message for the future model invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    role: InvocationMessageRole
    content: str = Field(min_length=1, strict=True)


class UserPromptOnlyRunSpecificationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UserPromptOnlyRunSpecificationFailureReason(StrEnum):
    UNSUPPORTED_CONFIGURATION = "unsupported_configuration"


class UserPromptOnlyRunSpecificationSuccess(BaseModel):
    """One immutable future invocation retaining its complete input source chain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyRunSpecificationFormatIdentity
    outcome: UserPromptOnlyRunSpecificationOutcome
    source_preparation: InstanceOf[UserPromptOnlyBaselineInputPreparationSuccess]
    runner_configuration: UserPromptOnlyExecutableRunnerConfiguration
    system_prompt: None = None
    messages: tuple[InvocationMessage, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_success(self) -> UserPromptOnlyRunSpecificationSuccess:
        _validate_common(
            self.format_identity,
            self.outcome,
            UserPromptOnlyRunSpecificationOutcome.SUCCEEDED,
        )
        if self.runner_configuration != QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION:
            raise ValueError("run specification success requires the supported configuration")
        expected_messages = (
            InvocationMessage(
                role=InvocationMessageRole.USER,
                content=self.source_preparation.baseline_input,
            ),
        )
        if self.messages != expected_messages:
            raise ValueError("invocation messages must contain only the exact baseline input")
        return self


class UserPromptOnlyRunSpecificationFailure(BaseModel):
    """Closed evidence that an explicitly supplied runner configuration is unsupported."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyRunSpecificationFormatIdentity
    outcome: UserPromptOnlyRunSpecificationOutcome
    reason: UserPromptOnlyRunSpecificationFailureReason
    source_preparation: InstanceOf[UserPromptOnlyBaselineInputPreparationSuccess]
    runner_configuration: UserPromptOnlyExecutableRunnerConfiguration

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyRunSpecificationFailure:
        _validate_common(
            self.format_identity,
            self.outcome,
            UserPromptOnlyRunSpecificationOutcome.FAILED,
        )
        if self.reason is not UserPromptOnlyRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION:
            raise ValueError("run specification failure requires the supported reason")
        if self.runner_configuration == QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION:
            raise ValueError(
                "unsupported configuration evidence requires a noncanonical configuration"
            )
        return self


def _validate_common(
    format_identity: UserPromptOnlyRunSpecificationFormatIdentity,
    outcome: UserPromptOnlyRunSpecificationOutcome,
    expected_outcome: UserPromptOnlyRunSpecificationOutcome,
) -> None:
    if format_identity != CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1:
        raise ValueError("run specification requires the supported format identity")
    if outcome is not expected_outcome:
        raise ValueError(f"run specification requires the {expected_outcome.value} outcome")
