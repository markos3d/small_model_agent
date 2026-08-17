"""Build one canonical user-prompt-only task trace from completed evidence."""

from __future__ import annotations

from pydantic import ValidationError

from smc.domain.user_prompt_only_execution_attempt_set import (
    UserPromptOnlyTaskExecutionAttempt,
    validate_canonical_user_prompt_only_execution_attempt,
)
from smc.domain.user_prompt_only_runtime_observation import (
    UserPromptOnlyRuntimeObservation,
    validate_canonical_user_prompt_only_runtime_observation,
)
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

type UserPromptOnlyTraceConstructionResult = (
    UserPromptOnlyTrace | UserPromptOnlyTraceConstructionFailure
)


class DeterministicUserPromptOnlyTraceBuilder:
    """Create one identity-preserving task trace in memory or fail closed."""

    def build(
        self,
        run_id: str,
        attempt: UserPromptOnlyTaskExecutionAttempt,
        observation: UserPromptOnlyRuntimeObservation,
    ) -> UserPromptOnlyTraceConstructionResult:
        try:
            validate_canonical_user_prompt_only_execution_attempt(attempt)
            validate_canonical_user_prompt_only_runtime_observation(observation)
        except (TypeError, ValueError):
            return _failure(
                UserPromptOnlyTraceConstructionFailureReason.NONCANONICAL_SOURCE_EVIDENCE
            )
        if observation.source_attempt is not attempt:
            return _failure(UserPromptOnlyTraceConstructionFailureReason.DISCONNECTED_OBSERVATION)
        try:
            return UserPromptOnlyTrace(
                format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
                run_id=run_id,
                source_attempt=attempt,
                source_observation=observation,
            )
        except ValidationError:
            return _failure(UserPromptOnlyTraceConstructionFailureReason.INVALID_RUN_ID)


def _failure(
    reason: UserPromptOnlyTraceConstructionFailureReason,
) -> UserPromptOnlyTraceConstructionFailure:
    return UserPromptOnlyTraceConstructionFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
        outcome=UserPromptOnlyTraceConstructionOutcome.FAILED,
        reason=reason,
    )
