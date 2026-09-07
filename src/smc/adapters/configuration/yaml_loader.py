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
            benchmark_traces_path = config.storage.benchmark_traces_path
            if not benchmark_traces_path.is_absolute():
                benchmark_traces_path = (project_root / benchmark_traces_path).resolve()
            authentication_registry_path = (
                config.benchmark.human_scorer_authentication_registry_path
            )
            authentication_registry_path = self._resolve_preserving_final_component(
                project_root,
                authentication_registry_path,
            )
            if benchmark_traces_path == storage_path:
                raise ConfigurationError(
                    "benchmark trace database path must differ from the artifact "
                    f"index path: {benchmark_traces_path}"
                )
            knowledge_paths = {
                name: self._resolve_knowledge_path(project_root, path)
                for name, path in (
                    ("company", config.knowledge.company),
                    ("project", config.knowledge.project),
                    ("stack", config.knowledge.stack),
                )
            }
            self._validate_knowledge_paths(knowledge_paths)
            pattern_path = self._resolve_project_path(
                project_root,
                config.patterns,
                label="pattern location",
            )
            self._validate_pattern_path(pattern_path, knowledge_paths)
            return config.model_copy(
                update={
                    "project": config.project.model_copy(update={"root": project_root}),
                    "storage": config.storage.model_copy(
                        update={
                            "path": storage_path,
                            "benchmark_traces_path": benchmark_traces_path,
                        }
                    ),
                    "knowledge": config.knowledge.model_copy(update=knowledge_paths),
                    "patterns": pattern_path,
                    "benchmark": config.benchmark.model_copy(
                        update={
                            "human_scorer_authentication_registry_path": (
                                authentication_registry_path
                            )
                        }
                    ),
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
            "storage": {
                "metadata": "sqlite",
                "path": ".smc/smc.db",
                "benchmark_traces_path": ".smc/benchmark-traces.db",
            },
            "scan": {
                "max_file_size_bytes": 2 * 1024 * 1024,
                "allow_internal_symlinks": True,
            },
            "knowledge": {
                "company": "knowledge/company",
                "project": "knowledge/project",
                "stack": "knowledge/stack",
            },
            "patterns": "patterns",
            "execution": {"enabled": False, "test_commands": {}},
            "benchmark": {
                "runner": {
                    "base_url": "http://localhost:8000",
                    "served_model_id": "unsloth/Qwen3.8-27B-NVFP4",
                    "request_timeout_ms": 3_600_000,
                },
                "human_scorer_authentication_registry_path": (
                    ".smc/human-scorer-authentication.json"
                ),
            },
        }
        output = StringIO()
        self._yaml.dump(data, output)
        return output.getvalue()

    @staticmethod
    def _resolve_knowledge_path(project_root: Path, path: Path) -> Path:
        return YamlConfigLoader._resolve_project_path(
            project_root,
            path,
            label="knowledge location",
        )

    @staticmethod
    def _resolve_preserving_final_component(project_root: Path, path: Path) -> Path:
        candidate = path if path.is_absolute() else project_root / path
        return candidate.parent.resolve() / candidate.name

    @staticmethod
    def _resolve_project_path(project_root: Path, path: Path, *, label: str) -> Path:
        resolved = path.resolve() if path.is_absolute() else (project_root / path).resolve()
        if not resolved.is_relative_to(project_root):
            raise ConfigurationError(
                f"{label} must remain inside project root {project_root}: {path}"
            )
        return resolved

    @staticmethod
    def _validate_knowledge_paths(paths: dict[str, Path]) -> None:
        ordered = sorted(paths.items())
        for index, (left_name, left_path) in enumerate(ordered):
            for right_name, right_path in ordered[index + 1 :]:
                if left_path.is_relative_to(right_path) or right_path.is_relative_to(left_path):
                    raise ConfigurationError(
                        "knowledge locations must be distinct and non-overlapping: "
                        f"{left_name}={left_path}, {right_name}={right_path}"
                    )

    @staticmethod
    def _validate_pattern_path(pattern_path: Path, knowledge_paths: dict[str, Path]) -> None:
        for name, knowledge_path in sorted(knowledge_paths.items()):
            if pattern_path.is_relative_to(knowledge_path) or knowledge_path.is_relative_to(
                pattern_path
            ):
                raise ConfigurationError(
                    "pattern and knowledge locations must be non-overlapping: "
                    f"patterns={pattern_path}, {name}={knowledge_path}"
                )
