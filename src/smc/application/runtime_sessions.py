"""Task-scoped runtime artifacts with explicit retention and optimistic revisions."""

from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RuntimeSession(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    revision: int = Field(default=1, ge=1, strict=True)
    task: str = Field(min_length=1, max_length=20000)
    phase: Literal["analyze", "plan", "execute", "verify", "completed", "failed"]
    created_at: datetime
    expires_at: datetime
    artifact: dict[str, object]

    @model_validator(mode="after")
    def validate_retention(self) -> "RuntimeSession":
        if self.created_at.tzinfo is None or self.expires_at.tzinfo is None:
            raise ValueError("session timestamps require timezone information")
        if self.expires_at <= self.created_at:
            raise ValueError("session expiry must follow creation")
        return self


class SessionStore(Protocol):
    def create(self, session: RuntimeSession) -> None: ...
    def get(self, session_id: str) -> RuntimeSession | None: ...
    def list(self) -> tuple[RuntimeSession, ...]: ...
    def update(self, session: RuntimeSession) -> None: ...
    def delete(self, session_id: str) -> None: ...
    def expire(self, now: datetime) -> int: ...


def requires_recovery_retention(session: RuntimeSession) -> bool:
    return session.artifact.get("kind") == "controlled_patch" and session.artifact.get("state") in (
        "applying",
        "applied",
        "recovery_required",
    )


class MemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, RuntimeSession] = {}

    def create(self, session: RuntimeSession) -> None:
        if session.revision != 1:
            raise ValueError("invalid_initial_revision")
        if session.id in self._sessions:
            raise ValueError("session_exists")
        self._sessions[session.id] = session.model_copy(deep=True)

    def get(self, session_id: str) -> RuntimeSession | None:
        session = self._sessions.get(session_id)
        return session.model_copy(deep=True) if session else None

    def list(self) -> tuple[RuntimeSession, ...]:
        return tuple(item.model_copy(deep=True) for _, item in sorted(self._sessions.items()))

    def update(self, session: RuntimeSession) -> None:
        previous = self._sessions.get(session.id)
        if previous is None or session.revision != previous.revision + 1:
            raise ValueError("session_revision_conflict")
        self._sessions[session.id] = session.model_copy(deep=True)

    def delete(self, session_id: str) -> None:
        session = self._sessions.get(session_id)
        if session is not None and requires_recovery_retention(session):
            raise ValueError("patch_recovery_pending")
        self._sessions.pop(session_id, None)

    def expire(self, now: datetime) -> int:
        expired = [
            item.id
            for item in self._sessions.values()
            if item.expires_at <= now and not requires_recovery_retention(item)
        ]
        for session_id in expired:
            self.delete(session_id)
        return len(expired)


def save_planning_session(store: SessionStore, task: str, artifact: dict[str, object]) -> str:
    now = datetime.now(UTC)
    completed = bool(artifact.get("complete"))
    session = RuntimeSession(
        id=uuid4().hex,
        task=task,
        phase="completed" if completed else "failed",
        created_at=now,
        expires_at=now + timedelta(hours=24 if completed else 72),
        artifact=artifact,
    )
    store.create(session)
    return session.id
