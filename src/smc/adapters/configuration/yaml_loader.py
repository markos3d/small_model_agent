from io import StringIO
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from smc.adapters.configuration.model import SmcConfig
from smc.domain.errors import ConfigurationError


class YamlConfigLoader:
    def __init__(self) -> None:
        self._yaml = YAML()
        self._yaml.default_flow_style = False

    def load(self, path: Path) -> SmcConfig:
        try:
            raw = self._yaml.load(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ConfigurationError(f"configuration must be a mapping: {path}")
            config = SmcConfig.model_validate(raw)
            base = path.parent.parent if path.parent.name == ".smc" else path.parent
            project_root = config.project.root
            if not project_root.is_absolute():
                project_root = (base / project_root).resolve()
            storage_path = config.storage.path
            if not storage_path.is_absolute():
                storage_path = (project_root / storage_path).resolve()
            return config.model_copy(
                update={
                    "project": config.project.model_copy(update={"root": project_root}),
                    "storage": config.storage.model_copy(update={"path": storage_path}),
                }
            )
        except (OSError, UnicodeError) as exc:
            raise ConfigurationError(f"cannot read configuration {path}: {exc}") from exc
        except (ValidationError, YAMLError) as exc:
            raise ConfigurationError(f"invalid configuration {path}: {exc}") from exc

    def render_default(self) -> str:
        data: dict[str, Any] = {
            "schema_version": 1,
            "project": {
                "name": "smc-project",
                "root": ".",
                "stacks": ["angular", "spring", "postgres"],
            },
            "storage": {"metadata": "sqlite", "path": ".smc/smc.db"},
            "scan": {
                "max_file_size_bytes": 2 * 1024 * 1024,
                "allow_internal_symlinks": True,
            },
        }
        output = StringIO()
        self._yaml.dump(data, output)
        return output.getvalue()
