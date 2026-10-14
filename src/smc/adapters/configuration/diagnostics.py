import os
from pathlib import Path

from smc.adapters.configuration.model import SmcConfig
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
                            "Correct `.smc/config.yaml` using the documented configuration schema."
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
                *self._runtime_checks(config),
            ),
            resolved,
        )

    @staticmethod
    def _runtime_checks(config: SmcConfig) -> tuple[DiagnosticCheck, ...]:
        """Report effective configuration without contacting or claiming healthy services."""
        checks = [
            DiagnosticCheck(
                name="llm-configuration",
                status=DiagnosticStatus.PASSED,
                message=(
                    "LLM configuration is valid via benchmark.runner for planning, patch "
                    "generation and benchmarks; endpoint availability, served model and "
                    "chat tokenizer are not checked"
                ),
            ),
        ]
        for name, provider in (
            ("embeddings", config.planning.embeddings),
            ("reranker", config.planning.reranker),
        ):
            if provider is None:
                status = DiagnosticStatus.NOT_CONFIGURED
                message = f"Optional planning.{name} is not configured"
                action = None
            elif config.planning.retrieval == "lexical":
                status = DiagnosticStatus.WARNING
                message = f"planning.{name} is configured but unused by lexical retrieval"
                action = "Set planning.retrieval to hybrid to use the configured provider."
            else:
                status = DiagnosticStatus.PASSED
                message = (
                    f"planning.{name} configuration is valid for hybrid retrieval; "
                    "service availability and served model are not checked"
                )
                action = None
            checks.append(DiagnosticCheck(f"{name}-configuration", status, message, action))

        bindings = len(config.planning.mcp_read_tools)
        checks.append(
            DiagnosticCheck(
                name="mcp-configuration",
                status=DiagnosticStatus.PASSED if bindings else DiagnosticStatus.NOT_CONFIGURED,
                message=(
                    f"{bindings} read-only MCP bindings configured; remote availability and "
                    "tool capabilities are not checked"
                    if bindings
                    else "No optional read-only MCP bindings are configured"
                ),
            )
        )
        if not config.execution.enabled:
            checks.append(
                DiagnosticCheck(
                    name="execution-configuration",
                    status=DiagnosticStatus.NOT_CONFIGURED,
                    message="Patch application is disabled; patch preview remains available",
                )
            )
        elif not config.execution.test_commands:
            checks.append(
                DiagnosticCheck(
                    name="execution-configuration",
                    status=DiagnosticStatus.WARNING,
                    message="Patch application is enabled without verification commands",
                    corrective_action=(
                        "Configure execution.test_commands to verify applied patches."
                    ),
                )
            )
        else:
            checks.append(
                DiagnosticCheck(
                    name="execution-configuration",
                    status=DiagnosticStatus.PASSED,
                    message=(
                        f"Patch application is enabled with {len(config.execution.test_commands)} "
                        "verification commands; executables and test outcomes are not checked"
                    ),
                )
            )
        return tuple(checks)
