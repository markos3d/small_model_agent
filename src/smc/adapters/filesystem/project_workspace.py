from collections.abc import Callable
from pathlib import Path

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.application.dto import InitializeRequest, InitializeResult
from smc.application.ports.artifact_index import ArtifactIndexPort


class FilesystemProjectWorkspace:
    _DIRECTORIES = (
        ".smc/cache",
        ".smc/index",
        ".smc/sessions",
        ".smc/reports",
        "knowledge",
        "patterns",
    )

    def __init__(
        self,
        config_loader: YamlConfigLoader,
        index_factory: Callable[[Path], ArtifactIndexPort],
    ) -> None:
        self._config_loader = config_loader
        self._index_factory = index_factory

    def initialize(self, request: InitializeRequest) -> InitializeResult:
        root = request.root.resolve()
        root.mkdir(parents=True, exist_ok=True)
        created: list[str] = []
        existing: list[str] = []

        for relative in self._DIRECTORIES:
            target = root / relative
            if target.exists():
                existing.append(relative)
            else:
                target.mkdir(parents=True)
                created.append(relative)

        config_path = root / ".smc/config.yaml"
        if config_path.exists():
            existing.append(".smc/config.yaml")
        else:
            config_path.write_text(self._config_loader.render_default(), encoding="utf-8")
            created.append(".smc/config.yaml")

        database_path = root / ".smc/smc.db"
        database_existed = database_path.exists()
        self._index_factory(database_path).initialize()
        (existing if database_existed else created).append(".smc/smc.db")

        return InitializeResult(
            root=root,
            created=tuple(sorted(created)),
            existing=tuple(sorted(existing)),
        )
