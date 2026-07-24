import os
import sqlite3
import sys
from pathlib import Path

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.application.dto import DiagnosticCheck, DiagnosticReport
from smc.domain.errors import ConfigurationError


class LocalEnvironmentProbe:
    def __init__(self, config_loader: YamlConfigLoader) -> None:
        self._config_loader = config_loader

    def run(self, root: Path) -> DiagnosticReport:
        resolved_root = root.resolve()
        checks = [
            self._python_check(),
            self._repository_check(resolved_root),
            self._runtime_directory_check(resolved_root),
            self._configuration_check(resolved_root),
            DiagnosticCheck(
                name="sqlite",
                status="passed",
                message=f"SQLite {sqlite3.sqlite_version} is available",
            ),
            DiagnosticCheck(
                name="later-providers",
                status="not_configured",
                message="vLLM, embeddings, reranker, and Redis are not required in Phase 0",
            ),
        ]
        return DiagnosticReport(root=resolved_root, checks=tuple(checks))

    @staticmethod
    def _python_check() -> DiagnosticCheck:
        supported = sys.version_info >= (3, 12)
        return DiagnosticCheck(
            name="python",
            status="passed" if supported else "failed",
            message=f"Python {sys.version.split()[0]} detected",
            corrective_action=None if supported else "Install Python 3.12 or newer.",
        )

    @staticmethod
    def _repository_check(root: Path) -> DiagnosticCheck:
        supported = root.is_dir() and os.access(root, os.R_OK)
        return DiagnosticCheck(
            name="repository",
            status="passed" if supported else "failed",
            message=f"Repository root: {root}",
            corrective_action=None if supported else "Use a readable repository directory.",
        )

    @staticmethod
    def _runtime_directory_check(root: Path) -> DiagnosticCheck:
        runtime = root / ".smc"
        supported = runtime.is_dir() and os.access(runtime, os.W_OK)
        return DiagnosticCheck(
            name="runtime-directory",
            status="passed" if supported else "failed",
            message=f"Runtime directory: {runtime}",
            corrective_action=None if supported else "Run `smc init` in the repository.",
        )

    def _configuration_check(self, root: Path) -> DiagnosticCheck:
        config_path = root / ".smc/config.yaml"
        try:
            self._config_loader.load(config_path)
            return DiagnosticCheck(
                name="configuration",
                status="passed",
                message=f"Valid configuration: {config_path}",
            )
        except ConfigurationError as exc:
            return DiagnosticCheck(
                name="configuration",
                status="failed",
                message=str(exc),
                corrective_action="Run `smc init` or correct .smc/config.yaml.",
            )
