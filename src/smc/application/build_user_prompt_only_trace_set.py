"""Build one complete canonical user-prompt-only trace set for one suite run."""

from __future__ import annotations

from smc.application.build_user_prompt_only_trace import DeterministicUserPromptOnlyTraceBuilder
from smc.domain.user_prompt_only_runtime_observation_set import (
    UserPromptOnlyRuntimeObservationSet,
    validate_canonical_user_prompt_only_runtime_observation_set,
)
from smc.domain.user_prompt_only_trace import UserPromptOnlyTrace
from smc.domain.user_prompt_only_trace_construction import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
    UserPromptOnlyTraceConstructionFailure,
    UserPromptOnlyTraceConstructionFailureReason,
    UserPromptOnlyTraceConstructionOutcome,
)
from smc.domain.user_prompt_only_trace_set import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
    UserPromptOnlyTraceSet,
)

type UserPromptOnlyTraceSetConstructionResult = (
    UserPromptOnlyTraceSet | UserPromptOnlyTraceConstructionFailure
)


class DeterministicUserPromptOnlyTraceSetBuilder:
    """Create one trace per observation for one suite run or fail closed."""

    def __init__(self) -> None:
        self._trace_builder = DeterministicUserPromptOnlyTraceBuilder()

    def build(
        self,
        run_id: str,
        observation_set: UserPromptOnlyRuntimeObservationSet,
    ) -> UserPromptOnlyTraceSetConstructionResult:
        try:
            validate_canonical_user_prompt_only_runtime_observation_set(observation_set)
        except (TypeError, ValueError):
            return UserPromptOnlyTraceConstructionFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_CONSTRUCTION_V1,
                outcome=UserPromptOnlyTraceConstructionOutcome.FAILED,
                reason=UserPromptOnlyTraceConstructionFailureReason.NONCANONICAL_SOURCE_EVIDENCE,
            )

        traces: list[UserPromptOnlyTrace] = []
        for observation in observation_set.observations:
            built = self._trace_builder.build(run_id, observation.source_attempt, observation)
            if isinstance(built, UserPromptOnlyTraceConstructionFailure):
                return built
            traces.append(built)

        return UserPromptOnlyTraceSet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
            run_id=run_id,
            source_observation_set=observation_set,
            traces=tuple(traces),
        )
