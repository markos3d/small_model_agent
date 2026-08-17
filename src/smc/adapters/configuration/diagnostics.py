import os
from pathlib import Path

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.application.dto import (
    ConfigurationDiagnosticResult,
    DiagnosticCheck,
    DiagnosticConfiguration,
    DiagnosticStatus,
)
from smc.domain.errors import ConfigurationError


class YamlConfigurationProbe:
    def __init__(self, loader: YamlConfigLoader) -> None:
        self._loader = loader

    def inspect(self, root: Path) -> ConfigurationDiagnosticResult:
        path = root / ".smc/config.yaml"
        readable = path.is_file() and os.access(path, os.R_OK)
        file_check = DiagnosticCheck(
            name="configuration-file",
            status=DiagnosticStatus.PASSED if readable else DiagnosticStatus.FAILED,
            message=(
                f"Configuration file is readable: {path}"
                if readable
                else f"Configuration file is missing or unreadable: {path}"
            ),
            corrective_action=(
                None if readable else "Run `smc init` or restore read access to `.smc/config.yaml`."
            ),
        )
        if not readable:
            return ConfigurationDiagnosticResult((file_check,), None)

        try:
            config = self._loader.load(path)
        except ConfigurationError as error:
            return ConfigurationDiagnosticResult(
                (
                    file_check,
                    DiagnosticCheck(
                        name="configuration-schema",
                        status=DiagnosticStatus.FAILED,
                        message=str(error),
                        corrective_action=(
                            "Correct `.smc/config.yaml` using the documented Phase 0/1 schema."
                        ),
                    ),
                ),
                None,
            )

        resolved = DiagnosticConfiguration(
            project_root=config.project.root,
            sqlite_path=config.storage.path,
            benchmark_traces_path=config.storage.benchmark_traces_path,
            stacks=tuple(config.project.stacks),
            max_file_size_bytes=config.scan.max_file_size_bytes,
            allow_internal_symlinks=config.scan.allow_internal_symlinks,
        )
        stack_status = DiagnosticStatus.PASSED if resolved.stacks else DiagnosticStatus.WARNING
        stack_message = (
            f"Configured Phase 1 stacks: {', '.join(resolved.stacks)}"
            if resolved.stacks
            else "No Phase 1 stacks are declared; deterministic stack detection remains available"
        )
        return ConfigurationDiagnosticResult(
            (
                file_check,
                DiagnosticCheck(
                    name="configuration-schema",
                    status=DiagnosticStatus.PASSED,
                    message=f"Configuration schema version {config.schema_version} is valid",
                ),
                DiagnosticCheck(
                    name="resolved-paths",
                    status=DiagnosticStatus.PASSED,
                    message=(
                        f"Resolved repository root {resolved.project_root}, SQLite path "
                        f"{resolved.sqlite_path}, and benchmark trace database path "
                        f"{resolved.benchmark_traces_path}"
                    ),
                ),
                DiagnosticCheck(
                    name="configured-stacks",
                    status=stack_status,
                    message=stack_message,
                ),
            ),
            resolved,
        )
