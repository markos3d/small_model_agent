"""Closed run specification shared only by the three contextual baselines."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.manual_file_selection import ManualFilesBaselineInputPreparationSuccess
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyExecutableRunnerConfiguration,
)

type ContextualBaselineInputPreparationSuccess = (
    AgentsMdBaselineInputPreparationSuccess
    | ManualFilesBaselineInputPreparationSuccess
    | SmcContextBaselineInputPreparationSuccess
)


class ContextualBaselineRunSpecificationFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1 = (
    ContextualBaselineRunSpecificationFormatIdentity(
        name="canonical_contextual_baseline_run_specification", version=1
    )
)


class ContextualInvocationMessageRole(StrEnum):
    SYSTEM = "system"
    USER = "user"


class ContextualInvocationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    role: ContextualInvocationMessageRole
    content: str = Field(min_length=1, strict=True)


class ContextualBaselineRunSpecificationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ContextualBaselineRunSpecificationFailureReason(StrEnum):
    UNSUPPORTED_CONFIGURATION = "unsupported_configuration"


class ContextualBaselineRunSpecificationSuccess(BaseModel):
    """One exact system-context and user-task invocation for baseline B, C, or D."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineRunSpecificationFormatIdentity
    outcome: ContextualBaselineRunSpecificationOutcome
    source_preparation: (
        InstanceOf[AgentsMdBaselineInputPreparationSuccess]
        | InstanceOf[ManualFilesBaselineInputPreparationSuccess]
        | InstanceOf[SmcContextBaselineInputPreparationSuccess]
    )
    runner_configuration: UserPromptOnlyExecutableRunnerConfiguration
    system_prompt: str = Field(min_length=1, strict=True)
    messages: tuple[ContextualInvocationMessage, ...] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def validate_success(self) -> ContextualBaselineRunSpecificationSuccess:
        _validate_common(self.format_identity, self.outcome, expected_success=True)
        if self.runner_configuration != QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION:
            raise ValueError("contextual run specification requires the supported configuration")
        if self.system_prompt != self.source_preparation.baseline_input:
            raise ValueError("contextual system prompt must equal the exact baseline input")
        expected = (
            ContextualInvocationMessage(
                role=ContextualInvocationMessageRole.SYSTEM,
                content=self.source_preparation.baseline_input,
            ),
            ContextualInvocationMessage(
                role=ContextualInvocationMessageRole.USER,
                content=self.source_preparation.source_preparation.selected_task.prompt,
            ),
        )
        if self.messages != expected:
            raise ValueError("contextual invocation requires exact system and user messages")
        return self


class ContextualBaselineRunSpecificationFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineRunSpecificationFormatIdentity
    outcome: ContextualBaselineRunSpecificationOutcome
    reason: ContextualBaselineRunSpecificationFailureReason
    source_preparation: (
        InstanceOf[AgentsMdBaselineInputPreparationSuccess]
        | InstanceOf[ManualFilesBaselineInputPreparationSuccess]
        | InstanceOf[SmcContextBaselineInputPreparationSuccess]
    )
    runner_configuration: UserPromptOnlyExecutableRunnerConfiguration

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualBaselineRunSpecificationFailure:
        _validate_common(self.format_identity, self.outcome, expected_success=False)
        if (
            self.reason
            is not ContextualBaselineRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION
        ):
            raise ValueError("contextual run failure requires the supported reason")
        if self.runner_configuration == QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION:
            raise ValueError("unsupported evidence requires a noncanonical configuration")
        return self


def _validate_common(
    identity: ContextualBaselineRunSpecificationFormatIdentity,
    outcome: ContextualBaselineRunSpecificationOutcome,
    *,
    expected_success: bool,
) -> None:
    if identity != CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1:
        raise ValueError("contextual run specification requires the supported identity")
    expected = (
        ContextualBaselineRunSpecificationOutcome.SUCCEEDED
        if expected_success
        else ContextualBaselineRunSpecificationOutcome.FAILED
    )
    if outcome is not expected:
        raise ValueError(f"contextual run specification requires the {expected.value} outcome")
