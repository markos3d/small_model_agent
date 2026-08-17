"""Closed Phase 5 trace contract for one user-prompt-only task execution."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_execution_attempt_set import (
    UserPromptOnlyTaskExecutionAttempt,
    validate_canonical_user_prompt_only_execution_attempt,
)
from smc.domain.user_prompt_only_runtime_observation import (
    UserPromptOnlyRuntimeObservation,
    validate_canonical_user_prompt_only_runtime_observation,
)


class UserPromptOnlyTraceFormatIdentity(BaseModel):
    """Stable name and version of the single-task trace contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_TRACE_V1 = UserPromptOnlyTraceFormatIdentity(
    name="canonical_user_prompt_only_trace",
    version=1,
)

USER_PROMPT_ONLY_RUN_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class UserPromptOnlyTrace(BaseModel):
    """One suite-run ID and exact completed evidence for one task attempt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyTraceFormatIdentity
    run_id: str = Field(min_length=1, pattern=USER_PROMPT_ONLY_RUN_ID_PATTERN, strict=True)
    source_attempt: InstanceOf[UserPromptOnlyTaskExecutionAttempt]
    source_observation: InstanceOf[UserPromptOnlyRuntimeObservation]

    @property
    def task_id(self) -> str:
        """Derive the task part of this trace's identity from source evidence."""

        return self.source_attempt.task_id

    @property
    def trace_key(self) -> tuple[str, str]:
        """Return the version 1 suite-run/task trace identity."""

        return self.run_id, self.task_id

    @model_validator(mode="after")
    def validate_contract(self) -> UserPromptOnlyTrace:
        validate_canonical_user_prompt_only_trace(self)
        return self


def validate_canonical_user_prompt_only_trace(trace: UserPromptOnlyTrace) -> None:
    """Fail closed unless a trace retains one exact canonical completed chain."""

    if trace.format_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_V1:
        raise ValueError("user-prompt-only trace requires the supported format identity")
    validate_canonical_user_prompt_only_execution_attempt(trace.source_attempt)
    validate_canonical_user_prompt_only_runtime_observation(trace.source_observation)
    if trace.source_observation.source_attempt is not trace.source_attempt:
        raise ValueError("user-prompt-only trace requires exact attempt/observation continuity")
