from typing import Protocol

from smc.application.dto import InitializeRequest, InitializeResult


class ProjectWorkspacePort(Protocol):
    def initialize(self, request: InitializeRequest) -> InitializeResult: ...


class InitializableTraceSetStore(Protocol):
    """Create-and-migrate surface of the benchmark trace database store."""

    def initialize(self) -> None: ...
