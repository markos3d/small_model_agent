"""Application composition root."""

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.diagnostics.local_environment import LocalEnvironmentProbe
from smc.adapters.filesystem.project_workspace import FilesystemProjectWorkspace
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.application.diagnose_project import DiagnoseProject
from smc.application.initialize_project import InitializeProject


def build_initialize_project() -> InitializeProject:
    config_loader = YamlConfigLoader()
    workspace = FilesystemProjectWorkspace(
        config_loader=config_loader,
        index_factory=SQLiteArtifactIndex,
    )
    return InitializeProject(workspace)


def build_diagnose_project() -> DiagnoseProject:
    return DiagnoseProject(LocalEnvironmentProbe(YamlConfigLoader()))
