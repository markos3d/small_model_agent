from __future__ import annotations

from dataclasses import dataclass, field

from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_trace_construction import (
    UserPromptOnlyTraceConstructionFailure,
    UserPromptOnlyTraceConstructionFailureReason,
)
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetStored,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)
from tests.unit.test_user_prompt_only_trace_set import _observation_set, _trace_set


@dataclass
class _RecordingTraceSetStorageFake:
    values: dict[str, UserPromptOnlyTraceSet] = field(default_factory=dict)
    create_calls: int = 0
    get_calls: int = 0
    fail_create: bool = False

    def create(
        self,
        run_id: str,
        trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyTraceSet | None:
        self.create_calls += 1
        if self.fail_create:
            raise RuntimeError("host secret create failure")
        existing = self.values.get(run_id)
        if existing is None:
            self.values[run_id] = trace_set
        return existing

    def get(self, run_id: str) -> UserPromptOnlyTraceSet | None:
        self.get_calls += 1
        return self.values.get(run_id)


def _coordinator(
    storage: _RecordingTraceSetStorageFake,
) -> UserPromptOnlyTraceSetBuildAndStoreCoordinator:
    return UserPromptOnlyTraceSetBuildAndStoreCoordinator(
        DeterministicUserPromptOnlyTraceSetBuilder(),
        UserPromptOnlyTraceSetStorageCoordinator(storage),
    )


def test_coordinator_builds_and_stores_one_complete_trace_set_by_identity() -> None:
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(storage)
    observation_set = _observation_set()

    stored = coordinator.build_and_store("suite-run-001", observation_set)

    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    trace_set = stored.source_trace_set
    assert trace_set.run_id == "suite-run-001"
    assert trace_set.source_observation_set is observation_set
    assert storage.values["suite-run-001"] is trace_set
    for observation, trace in zip(observation_set.observations, trace_set.traces, strict=True):
        assert trace.source_observation is observation
        assert trace.source_attempt is observation.source_attempt

    lookup = UserPromptOnlyTraceSetStorageCoordinator(storage).get(
        GetUserPromptOnlyTraceSetRequest(run_id="suite-run-001")
    )
    assert isinstance(lookup, UserPromptOnlyTraceSetFound)
    assert lookup.source_trace_set is trace_set


def test_coordinator_passes_closed_construction_failures_without_storage_access() -> None:
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(storage)
    observation_set = _observation_set()

    invalid_run = coordinator.build_and_store(" invalid", observation_set)
    noncanonical = coordinator.build_and_store(
        "suite-run-001",
        observation_set.model_copy(
            update={"observations": tuple(reversed(observation_set.observations))}
        ),
    )

    assert isinstance(invalid_run, UserPromptOnlyTraceConstructionFailure)
    assert invalid_run.reason is UserPromptOnlyTraceConstructionFailureReason.INVALID_RUN_ID
    assert isinstance(noncanonical, UserPromptOnlyTraceConstructionFailure)
    assert noncanonical.reason is (
        UserPromptOnlyTraceConstructionFailureReason.NONCANONICAL_SOURCE_EVIDENCE
    )
    assert storage.create_calls == 0
    assert storage.get_calls == 0
    assert storage.values == {}


def test_coordinator_preserves_conflict_semantics_for_an_occupied_run_id() -> None:
    completed = _trace_set()
    storage = _RecordingTraceSetStorageFake(values={completed.run_id: completed})
    coordinator = _coordinator(storage)

    conflict = coordinator.build_and_store(completed.run_id, _observation_set())

    assert isinstance(conflict, UserPromptOnlyTraceStorageFailure)
    assert conflict.reason is UserPromptOnlyTraceStorageFailureReason.ALREADY_EXISTS
    assert storage.values[completed.run_id] is completed


def test_coordinator_preserves_sanitized_storage_failure_semantics() -> None:
    storage = _RecordingTraceSetStorageFake(fail_create=True)
    coordinator = _coordinator(storage)

    failure = coordinator.build_and_store("suite-run-001", _observation_set())

    assert isinstance(failure, UserPromptOnlyTraceStorageFailure)
    assert failure.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
    assert failure.run_id == "suite-run-001"
    assert "host secret" not in failure.model_dump_json()
