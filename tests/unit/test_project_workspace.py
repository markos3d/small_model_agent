from pathlib import Path

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.filesystem.project_workspace import FilesystemProjectWorkspace
from smc.application.dto import InitializeRequest


class RecordingInitializable:
    def __init__(self, path: Path, log: list[Path]) -> None:
        self._path = path
        self._log = log

    def initialize(self) -> None:
        self._log.append(self._path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.touch()


def _workspace(index_paths: list[Path], trace_paths: list[Path]) -> FilesystemProjectWorkspace:
    return FilesystemProjectWorkspace(
        config_loader=YamlConfigLoader(),
        index_factory=lambda path: RecordingInitializable(path, index_paths),
        trace_store_factory=lambda path: RecordingInitializable(path, trace_paths),
    )


def test_initialize_constructs_both_stores_at_workspace_default_paths(tmp_path: Path) -> None:
    index_paths: list[Path] = []
    trace_paths: list[Path] = []

    result = _workspace(index_paths, trace_paths).initialize(InitializeRequest(root=tmp_path))

    root = tmp_path.resolve()
    assert index_paths == [root / ".smc/smc.db"]
    assert trace_paths == [root / ".smc/benchmark-traces.db"]
    assert ".smc/smc.db" in result.created
    assert ".smc/benchmark-traces.db" in result.created
    assert result.existing == ()


def test_initialize_reports_existing_benchmark_trace_database(tmp_path: Path) -> None:
    trace_database = tmp_path / ".smc/benchmark-traces.db"
    trace_database.parent.mkdir(parents=True)
    trace_database.touch()

    result = _workspace([], []).initialize(InitializeRequest(root=tmp_path))

    assert ".smc/benchmark-traces.db" in result.existing
    assert ".smc/benchmark-traces.db" not in result.created
    assert ".smc/smc.db" in result.created
