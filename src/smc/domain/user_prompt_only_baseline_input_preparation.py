"""Closed Phase 5 contract for preparing one user-prompt-only baseline input."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess


class UserPromptOnlyBaselineInputPreparationFormatIdentity(BaseModel):
    """Stable name and version of the user-prompt-only input contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1 = (
    UserPromptOnlyBaselineInputPreparationFormatIdentity(
        name="canonical_user_prompt_only_baseline_input_preparation",
        version=1,
    )
)


class UserPromptOnlyBaselineInputPreparationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UserPromptOnlyBaselineInputPreparationFailureReason(StrEnum):
    UNSUPPORTED_BASELINE_IDENTITY = "unsupported_baseline_identity"


class UserPromptOnlyBaselineInputPreparationSuccess(BaseModel):
    """The exact task prompt with its complete successful preparation source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyBaselineInputPreparationFormatIdentity
    outcome: UserPromptOnlyBaselineInputPreparationOutcome
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]
    baseline_input: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_success(self) -> UserPromptOnlyBaselineInputPreparationSuccess:
        _validate_common(
            self.format_identity,
            self.outcome,
            UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED,
        )
        if (
            self.source_preparation.baseline_identity
            is not BenchmarkBaselineIdentity.USER_PROMPT_ONLY
        ):
            raise ValueError("user-prompt-only input requires the user_prompt_only baseline")
        if self.baseline_input != self.source_preparation.selected_task.prompt:
            raise ValueError("user-prompt-only baseline input must equal the exact task prompt")
        return self


class UserPromptOnlyBaselineInputPreparationFailure(BaseModel):
    """Closed evidence that a successful preparation names another baseline."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyBaselineInputPreparationFormatIdentity
    outcome: UserPromptOnlyBaselineInputPreparationOutcome
    reason: UserPromptOnlyBaselineInputPreparationFailureReason
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyBaselineInputPreparationFailure:
        _validate_common(
            self.format_identity,
            self.outcome,
            UserPromptOnlyBaselineInputPreparationOutcome.FAILED,
        )
        if (
            self.reason
            is not UserPromptOnlyBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
        ):
            raise ValueError("user-prompt-only input preparation requires the supported reason")
        if self.source_preparation.baseline_identity is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
            raise ValueError(
                "unsupported baseline evidence requires a non-user_prompt_only baseline"
            )
        return self


def _validate_common(
    format_identity: UserPromptOnlyBaselineInputPreparationFormatIdentity,
    outcome: UserPromptOnlyBaselineInputPreparationOutcome,
    expected_outcome: UserPromptOnlyBaselineInputPreparationOutcome,
) -> None:
    if format_identity != CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1:
        raise ValueError("user-prompt-only input preparation requires the supported identity")
    if outcome is not expected_outcome:
        raise ValueError(
            f"user-prompt-only input preparation requires the {expected_outcome.value} outcome"
        )
