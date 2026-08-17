import sqlite3
from pathlib import Path

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceSetStored,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _database_path(tmp_path: Path) -> Path:
    return tmp_path / "benchmark" / "traces.db"


def _coordinator(tmp_path: Path) -> UserPromptOnlyTraceSetStorageCoordinator:
    store = SQLiteUserPromptOnlyTraceSetStore(_database_path(tmp_path))
    store.initialize()
    return UserPromptOnlyTraceSetStorageCoordinator(store)


def _canonical_bytes(trace_set: UserPromptOnlyTraceSet) -> bytes:
    document = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, UserPromptOnlyTraceSetJsonDocument)
    return document.text.encode(document.encoding)


def _variant_trace_set(run_id: str) -> UserPromptOnlyTraceSet:
    text = _canonical_bytes(_trace_set(run_id)).decode("utf-8")
    variant_text = text.replace("Result for", "Divergent result for")
    assert variant_text != text
    decoded = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(variant_text.encode("utf-8"))
    assert isinstance(decoded, UserPromptOnlyTraceSetJsonDecodingSuccess)
    return decoded.trace_set


def test_complete_trace_sets_survive_production_sqlite_persistence(tmp_path: Path) -> None:
    coordinator = _coordinator(tmp_path)
    trace_set = _trace_set()

    stored = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    repeated = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    found = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id=trace_set.run_id))
    missing = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="suite-run-404"))

    assert isinstance(stored, UserPromptOnlyTraceSetStored)
    assert stored.source_trace_set is trace_set
    assert isinstance(repeated, UserPromptOnlyTraceSetStored)
    assert repeated.source_trace_set is trace_set
    assert isinstance(found, UserPromptOnlyTraceSetFound)
    assert found.source_trace_set == trace_set
    assert found.source_trace_set.run_id == trace_set.run_id
    validate_canonical_user_prompt_only_trace_set(found.source_trace_set)
    assert isinstance(missing, UserPromptOnlyTraceSetNotFound)
    assert missing.run_id == "suite-run-404"


def test_occupied_runs_report_closed_already_exists_without_replacement(tmp_path: Path) -> None:
    coordinator = _coordinator(tmp_path)
    trace_set = _trace_set()
    original_document = _canonical_bytes(trace_set)
    stored = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    assert isinstance(stored, UserPromptOnlyTraceSetStored)

    conflict = coordinator.store(
        StoreUserPromptOnlyTraceSetRequest(trace_set=_variant_trace_set(trace_set.run_id))
    )

    assert isinstance(conflict, UserPromptOnlyTraceStorageFailure)
    assert conflict.reason is UserPromptOnlyTraceStorageFailureReason.ALREADY_EXISTS
    with sqlite3.connect(_database_path(tmp_path)) as connection:
        rows = connection.execute(
            "SELECT run_id, document FROM user_prompt_only_trace_sets"
        ).fetchall()
    assert rows == [(trace_set.run_id, original_document)]


def test_invalid_stored_documents_report_closed_invalid_stored_evidence(tmp_path: Path) -> None:
    coordinator = _coordinator(tmp_path)
    foreign_bytes = _canonical_bytes(_trace_set("different-run"))
    with sqlite3.connect(_database_path(tmp_path)) as connection:
        connection.execute(
            "INSERT INTO user_prompt_only_trace_sets(run_id, document) VALUES (?, ?)",
            ("corrupt-run", b"not a canonical trace-set document\n"),
        )
        connection.execute(
            "INSERT INTO user_prompt_only_trace_sets(run_id, document) VALUES (?, ?)",
            ("requested-run", foreign_bytes),
        )

    corrupt = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="corrupt-run"))
    mismatched = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id="requested-run"))
    occupied = coordinator.store(
        StoreUserPromptOnlyTraceSetRequest(trace_set=_trace_set("corrupt-run"))
    )

    assert isinstance(corrupt, UserPromptOnlyTraceStorageFailure)
    assert corrupt.reason is UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE
    assert isinstance(mismatched, UserPromptOnlyTraceStorageFailure)
    assert mismatched.reason is UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE
    assert isinstance(occupied, UserPromptOnlyTraceStorageFailure)
    assert occupied.reason is UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE


def test_unavailable_databases_report_closed_storage_unavailable(tmp_path: Path) -> None:
    store = SQLiteUserPromptOnlyTraceSetStore(tmp_path / "absent" / "traces.db")
    coordinator = UserPromptOnlyTraceSetStorageCoordinator(store)
    trace_set = _trace_set()

    write_failure = coordinator.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    read_failure = coordinator.get(GetUserPromptOnlyTraceSetRequest(run_id=trace_set.run_id))

    assert isinstance(write_failure, UserPromptOnlyTraceStorageFailure)
    assert write_failure.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
    assert isinstance(read_failure, UserPromptOnlyTraceStorageFailure)
    assert read_failure.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
    assert "absent" not in write_failure.model_dump_json()
    assert "absent" not in read_failure.model_dump_json()
