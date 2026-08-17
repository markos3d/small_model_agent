"""Persistence-neutral seam for immutable user-prompt-only trace sets."""

from typing import Protocol

from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet


class UserPromptOnlyTraceSetStoragePort(Protocol):
    """Create and read one immutable trace set under its suite-run ID."""

    def create(
        self,
        run_id: str,
        trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyTraceSet | None: ...

    def get(self, run_id: str) -> UserPromptOnlyTraceSet | None: ...
