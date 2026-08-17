from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from smc.application.ports.user_prompt_only_trace_set_storage import (
    UserPromptOnlyTraceSetInvalidStoredEvidenceError,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceSetStored,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


@dataclass
class _TraceSetStorageFake:
    values: dict[str, UserPromptOnlyTraceSet] = field(default_factory=dict)
    fail_create: bool = False
    fail_get: bool = False
    invalid_create: bool = False
    invalid_get: bool = False

    def create(
        self,
        run_id: str,
        trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyTraceSet | None:
        if self.invalid_create:
            raise UserPromptOnlyTraceSetInvalidStoredEvidenceError()
        if self.fail_create:
            raise RuntimeError("host secret create failure")
        existing = self.values.get(run_id)
        if existing is None:
            self.values[run_id] = trace_set
        return existing

    def get(self, run_id: str) -> UserPromptOnlyTraceSet | None:
        if self.invalid_get:
            raise UserPromptOnlyTraceSetInvalidStoredEvidenceError()
        if self.fail_get:
            raise RuntimeError("host secret read failure")
        return self.values.get(run_id)


def test_storage_seam_writes_and_reads_the_same_complete_trace_set() -> None:
    storage = _TraceSetStorageFake()
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(storage)
    trace_set = _trace_set()

    stored = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    found = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id=trace_set.run_id))

    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    assert stored.source_trace_set is trace_set
    assert storage.values[trace_set.run_id] is trace_set
    assert isinstance(found, UserPromptOnlyTraceSetFound)
    assert found.source_trace_set is trace_set
    assert found.source_trace_set.source_observation_set is trace_set.source_observation_set


def test_storage_seam_allows_only_identity_preserving_idempotent_create() -> None:
    trace_set = _trace_set()
    storage = _TraceSetStorageFake(values={trace_set.run_id: trace_set})
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(storage)

    repeated = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    conflict = coordinator.store(
        StoreUserPromptOnlyTraceSetRequest(trace_set=_trace_set(trace_set.run_id))
    )

    assert isinstance(repeated, UserPromptOnlyTraceSetStored)
    assert repeated.source_trace_set is trace_set
    assert isinstance(conflict, UserPromptOnlyTraceStorageFailure)
    assert conflict.reason is UserPromptOnlyTraceStorageFailureReason.ALREADY_EXISTS
    assert storage.values[trace_set.run_id] is trace_set


def test_storage_seam_returns_closed_not_found_and_sanitized_failures() -> None:
    storage = _TraceSetStorageFake()
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(storage)

    missing = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="suite-run-404"))
    assert isinstance(missing, UserPromptOnlyTraceSetNotFound)
    assert missing.run_id == "suite-run-404"

    storage.fail_create = True
    write_failure = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=_trace_set()))
    storage.fail_get = True
    read_failure = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="suite-run-001"))

    assert isinstance(write_failure, UserPromptOnlyTraceStorageFailure)
    assert write_failure.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
    assert isinstance(read_failure, UserPromptOnlyTraceStorageFailure)
    assert read_failure.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
    assert "host secret" not in write_failure.model_dump_json()
    assert "host secret" not in read_failure.model_dump_json()


def test_storage_seam_maps_the_marker_exception_to_invalid_stored_evidence() -> None:
    storage = _TraceSetStorageFake(invalid_create=True, invalid_get=True)
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(storage)
    trace_set = _trace_set()

    write_failure = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    read_failure = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id=trace_set.run_id))

    assert isinstance(write_failure, UserPromptOnlyTraceStorageFailure)
    assert write_failure.reason is (UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE)
    assert write_failure.run_id == trace_set.run_id
    assert isinstance(read_failure, UserPromptOnlyTraceStorageFailure)
    assert read_failure.reason is (UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE)
    assert read_failure.run_id == trace_set.run_id


def test_invalid_stored_evidence_marker_is_closed_and_argument_free() -> None:
    marker = UserPromptOnlyTraceSetInvalidStoredEvidenceError()

    assert marker.args == ()
    assert str(marker) == ""
    with pytest.raises(TypeError):
        UserPromptOnlyTraceSetInvalidStoredEvidenceError("stored detail")  # type: ignore[call-arg]


def test_storage_seam_rejects_invalid_or_mismatched_stored_evidence() -> None:
    valid = _trace_set()
    invalid = valid.model_copy(update={"traces": tuple(reversed(valid.traces))})
    storage = _TraceSetStorageFake(values={valid.run_id: invalid})
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(storage)

    invalid_result = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id=valid.run_id))
    storage.values = {"requested-run": _trace_set("different-run")}
    mismatch_result = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="requested-run"))

    assert isinstance(invalid_result, UserPromptOnlyTraceStorageFailure)
    assert invalid_result.reason is (
        UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE
    )
    assert isinstance(mismatch_result, UserPromptOnlyTraceStorageFailure)
    assert mismatch_result.reason is (
        UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE
    )
