from datetime import UTC, datetime, timedelta

import pytest

from smc.adapters.persistence.sqlite_runtime_sessions import SQLiteRuntimeSessions
from smc.application.runtime_sessions import (
    MemorySessionStore,
    RuntimeSession,
    save_planning_session,
)


@pytest.fixture(params=["memory", "sqlite"])
def store(request, tmp_path):
    (tmp_path / ".smc").mkdir()
    return MemorySessionStore() if request.param == "memory" else SQLiteRuntimeSessions(tmp_path)


def test_isolated_sessions_preserve_artifacts_and_expire_deterministically(store):
    success = save_planning_session(store, "task A", {"complete": True, "answer": "čćšđž"})
    failed = save_planning_session(store, "task B", {"complete": False, "raw_answer": "invalid"})
    assert success != failed
    assert store.get(success).artifact["answer"] == "čćšđž"
    assert "answer" not in store.get(failed).artifact
    assert len(store.list()) == 2
    assert store.expire(datetime.now(UTC) + timedelta(hours=25)) == 1
    assert store.get(success) is None
    assert store.get(failed) is not None
    assert store.expire(datetime.now(UTC) + timedelta(hours=73)) == 1
    assert store.list() == ()


def test_optimistic_revision_prevents_lost_updates(store):
    session_id = save_planning_session(store, "task", {"complete": True})
    session = store.get(session_id)
    newer = session.model_copy(update={"revision": 2, "artifact": {"answer": "new"}})
    store.update(newer)
    with pytest.raises(ValueError, match="session_revision_conflict"):
        store.update(newer)
    assert store.get(session_id).artifact == {"answer": "new"}
    store.delete(session_id)
    assert store.get(session_id) is None


def test_listing_missing_store_is_read_only(tmp_path):
    assert SQLiteRuntimeSessions(tmp_path).list() == ()
    assert not (tmp_path / ".smc").exists()


def test_session_rejects_ambiguous_naive_timestamps():
    with pytest.raises(ValueError, match="timezone"):
        RuntimeSession(
            id="a" * 32,
            task="task",
            phase="plan",
            artifact={},
            created_at=datetime(2026, 1, 1),
            expires_at=datetime(2026, 1, 2),
        )


@pytest.mark.parametrize("state", ["applying", "applied", "recovery_required"])
def test_recovery_journals_survive_expiration_and_explicit_deletion(store, state):
    session_id = save_planning_session(
        store, "patch task", {"kind": "controlled_patch", "state": state}
    )
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 0
    with pytest.raises(ValueError, match="patch_recovery_pending"):
        store.delete(session_id)
    assert store.get(session_id) is not None
