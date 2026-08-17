"""Build one complete trace set and delegate it unchanged to trace-set storage."""

from __future__ import annotations

from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_runtime_observation_set import (
    UserPromptOnlyRuntimeObservationSet,
)
from smc.domain.user_prompt_only_trace_construction import UserPromptOnlyTraceConstructionFailure
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceStoreResult

type UserPromptOnlyTraceSetBuildAndStoreResult = (
    UserPromptOnlyTraceConstructionFailure | UserPromptOnlyTraceStoreResult
)


class UserPromptOnlyTraceSetBuildAndStoreCoordinator:
    """Build one complete trace set, then store it unchanged or fail closed."""

    def __init__(
        self,
        builder: DeterministicUserPromptOnlyTraceSetBuilder,
        storage_coordinator: UserPromptOnlyTraceSetStorageCoordinator,
    ) -> None:
        self._builder = builder
        self._storage_coordinator = storage_coordinator

    def build_and_store(
        self,
        run_id: str,
        observation_set: UserPromptOnlyRuntimeObservationSet,
    ) -> UserPromptOnlyTraceSetBuildAndStoreResult:
        built = self._builder.build(run_id, observation_set)
        if isinstance(built, UserPromptOnlyTraceConstructionFailure):
            return built
        return self._storage_coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=built))
