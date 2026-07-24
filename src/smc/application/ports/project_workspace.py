from typing import Protocol

from smc.application.dto import InitializeRequest, InitializeResult


class ProjectWorkspacePort(Protocol):
    def initialize(self, request: InitializeRequest) -> InitializeResult: ...
