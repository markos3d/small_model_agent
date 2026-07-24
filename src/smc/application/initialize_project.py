from pathlib import Path

from smc.application.dto import InitializeRequest, InitializeResult
from smc.application.ports.project_workspace import ProjectWorkspacePort


class InitializeProject:
    def __init__(self, workspace: ProjectWorkspacePort) -> None:
        self._workspace = workspace

    def execute(self, root: Path) -> InitializeResult:
        return self._workspace.initialize(InitializeRequest(root=root))
