"""Persistence-neutral seam for immutable user-prompt-only trace sets."""

from typing import Protocol

from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet


class UserPromptOnlyTraceSetInvalidStoredEvidenceError(Exception):
    """Closed marker for stored evidence an adapter cannot return as an object.

    Carries no message, run ID, stored bytes, decoder evidence, or storage
    detail; it is the seam's only channel for undecodable or run-ID-mismatched
    stored trace-set documents.
    """

    def __init__(self) -> None:
        super().__init__()


class UserPromptOnlyTraceSetStoragePort(Protocol):
    """Create and read one immutable trace set under its suite-run ID."""

    def create(
        self,
        run_id: str,
        trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyTraceSet | None: ...

    def get(self, run_id: str) -> UserPromptOnlyTraceSet | None: ...
