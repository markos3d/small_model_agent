"""Durable preview, explicit apply, verification and guarded rollback of bounded patches."""

import difflib
from collections.abc import Mapping
from contextlib import AbstractContextManager
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import uuid4

from smc.application.runtime_sessions import RuntimeSession, SessionStore
from smc.domain.controlled_patch import ControlledPatch, ModelPatchProposal, PatchFile, patch_digest


class PatchFailure(Exception):
    pass


class PatchWorkspace(Protocol):
    def exclusive(self) -> AbstractContextManager[None]: ...
    def identity(self) -> tuple[str, str]: ...
    def read(self, path: str) -> str: ...
    def check(self, patch: ControlledPatch, *, rollback: bool = False) -> None: ...
    def replace(self, path: str, expected: str, content: str) -> None: ...
    def verify(self) -> list[dict[str, object]]: ...
    def has_changes(self) -> bool: ...


def prepare_controlled_patch(
    workspace: PatchWorkspace,
    task: str,
    original: Mapping[str, str],
    proposal: ModelPatchProposal,
) -> ControlledPatch:
    repository_id, commit = workspace.identity()
    if any(item.path not in original for item in proposal.files):
        raise PatchFailure("proposal_outside_scope")
    files = tuple(
        PatchFile(
            path=item.path,
            before=original[item.path],
            after=item.content,
            before_sha256=patch_digest(original[item.path]),
            after_sha256=patch_digest(item.content),
        )
        for item in proposal.files
        if original[item.path] != item.content
    )
    if not files:
        raise PatchFailure("empty_patch")
    patch = ControlledPatch(
        repository_id=repository_id,
        commit_sha=commit,
        task=task,
        rationale=proposal.rationale,
        files=files,
    )
    workspace.check(patch)
    return patch


def patch_diff(patch: ControlledPatch) -> str:
    chunks = []
    for item in patch.files:
        for line in difflib.unified_diff(
            item.before.splitlines(keepends=True),
            item.after.splitlines(keepends=True),
            fromfile="a/" + item.path,
            tofile="b/" + item.path,
        ):
            chunks.append(
                line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
            )
    return "".join(chunks)


class ControlledExecution:
    def __init__(
        self, workspace: PatchWorkspace, store: SessionStore, *, enabled: bool = False
    ) -> None:
        self._workspace, self._store, self._enabled = workspace, store, enabled

    def prepare(
        self, patch: ControlledPatch, *, generation: dict[str, object] | None = None
    ) -> RuntimeSession:
        with self._workspace.exclusive():
            return self._prepare(patch, generation or {})

    def _prepare(self, patch: ControlledPatch, generation: dict[str, object]) -> RuntimeSession:
        self._workspace.check(patch)
        now = datetime.now(UTC)
        session = RuntimeSession(
            id=uuid4().hex,
            task=patch.task,
            phase="plan",
            created_at=now,
            expires_at=now + timedelta(hours=72),
            artifact={
                "kind": "controlled_patch",
                "state": "prepared",
                "patch": patch.model_dump(mode="json"),
                "diff": patch_diff(patch),
                "tests": [],
                "verification": "not_run",
                "source_modified": False,
                "generation": generation,
            },
        )
        self._store.create(session)
        return session

    def _load(
        self, session_id: str, *, require_commit: bool = True
    ) -> tuple[RuntimeSession, ControlledPatch]:
        session = self._store.get(session_id)
        if session is None or session.artifact.get("kind") != "controlled_patch":
            raise PatchFailure("patch_session_not_found")
        patch = ControlledPatch.model_validate(session.artifact["patch"])
        repository_id, commit = self._workspace.identity()
        if repository_id != patch.repository_id or (require_commit and commit != patch.commit_sha):
            raise PatchFailure("repository_changed")
        return session, patch

    def _save(
        self, session: RuntimeSession, *, state: str, phase: str, **values: object
    ) -> RuntimeSession:
        changed = RuntimeSession.model_validate(
            {
                **session.model_dump(),
                "revision": session.revision + 1,
                "phase": phase,
                "artifact": {**session.artifact, **values, "state": state},
            }
        )
        self._store.update(changed)
        return changed

    def apply(self, session_id: str) -> RuntimeSession:
        if not self._enabled:
            raise PatchFailure("execution_disabled")
        with self._workspace.exclusive():
            return self._apply(session_id)

    def _apply(self, session_id: str) -> RuntimeSession:
        session, patch = self._load(session_id)
        if session.artifact["state"] != "prepared" or session.expires_at <= datetime.now(UTC):
            raise PatchFailure("patch_not_prepared")
        self._workspace.check(patch)
        # Commit recovery evidence before the first write. A crash leaves an explicit journal.
        session = self._save(session, state="applying", phase="execute")
        try:
            for item in patch.files:
                self._workspace.replace(item.path, item.before, item.after)
        except Exception:
            try:
                self._restore(patch)
            except Exception:
                return self._save(
                    session,
                    state="recovery_required",
                    phase="failed",
                    reason="apply_failed",
                    source_modified=True,
                )
            return self._save(
                session,
                state="rolled_back",
                phase="failed",
                reason="apply_failed",
                source_modified=False,
            )
        session = self._save(session, state="applied", phase="verify", source_modified=True)
        try:
            tests = self._workspace.verify()
            # A successful test command is not permission to rewrite the proposed source.
            if any(self._workspace.read(item.path) != item.after for item in patch.files):
                tests.append({"status": "failed", "reason": "verification_changed_patch"})
        except Exception:
            tests = [{"status": "failed", "reason": "verification_failed"}]
        verification = (
            "not_run"
            if not tests
            else ("passed" if all(item.get("status") == "passed" for item in tests) else "failed")
        )
        session = self._save(
            session, state="applied", phase="verify", tests=tests, verification=verification
        )
        if any(item.get("status") != "passed" for item in tests):
            return self._rollback(session_id, reason="verification_failed")
        return session

    def _restore(self, patch: ControlledPatch) -> None:
        self._workspace.check(patch, rollback=True)
        for item in reversed(patch.files):
            current = self._workspace.read(item.path)
            if current == item.after:
                self._workspace.replace(item.path, item.after, item.before)

    def rollback(self, session_id: str, *, reason: str = "requested") -> RuntimeSession:
        with self._workspace.exclusive():
            return self._rollback(session_id, reason=reason)

    def _rollback(self, session_id: str, *, reason: str) -> RuntimeSession:
        session, patch = self._load(session_id, require_commit=False)
        if session.artifact["state"] not in ("applied", "applying", "recovery_required"):
            raise PatchFailure("patch_not_applied")
        # Rollback stays available after disabling execution; it never overwrites later user edits.
        try:
            self._restore(patch)
        except Exception:
            return self._save(
                session,
                state="recovery_required",
                phase="failed",
                reason="rollback_conflict",
                source_modified=True,
            )
        return self._save(
            session,
            state="rolled_back",
            phase="completed",
            reason=reason,
            source_modified=self._workspace.has_changes(),
        )

    def finalize(self, session_id: str) -> RuntimeSession:
        with self._workspace.exclusive():
            session, patch = self._load(session_id, require_commit=False)
            if session.artifact["state"] != "applied":
                raise PatchFailure("patch_not_applied")
            if any(self._workspace.read(item.path) != item.after for item in patch.files):
                raise PatchFailure("source_changed")
            return self._save(session, state="finalized", phase="completed")
