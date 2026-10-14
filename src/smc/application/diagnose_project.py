from pathlib import Path

from smc.application.dto import (
    DiagnosticCheck,
    DiagnosticFailureKind,
    DiagnosticReport,
    DiagnosticStatus,
)
from smc.application.ports.diagnostic_probe import (
    ConfigurationDiagnosticPort,
    EnvironmentDiagnosticPort,
    SQLiteDiagnosticPort,
)


class DiagnoseProject:
    _ORDER = {
        name: position
        for position, name in enumerate(
            (
                "python-runtime",
                "project-path",
                "configuration-file",
                "configuration-schema",
                "resolved-paths",
                "configured-repository-root",
                "runtime-directory",
                "sqlite-path",
                "benchmark-traces-path",
                "sqlite-runtime",
                "sqlite-initialization",
                "sqlite-schema",
                "benchmark-traces-initialization",
                "benchmark-traces-schema",
                "repository-traversal",
                "configured-stacks",
                "llm-configuration",
                "embeddings-configuration",
                "reranker-configuration",
                "mcp-configuration",
                "execution-configuration",
                "deferred-providers",
            )
        )
    }

    def __init__(
        self,
        configuration_probe: ConfigurationDiagnosticPort,
        environment_probe: EnvironmentDiagnosticPort,
        sqlite_probe: SQLiteDiagnosticPort,
    ) -> None:
        self._configuration_probe = configuration_probe
        self._environment_probe = environment_probe
        self._sqlite_probe = sqlite_probe

    def execute(self, root: Path) -> DiagnosticReport:
        requested_root = root.resolve()
        configuration_result = self._configuration_probe.inspect(requested_root)
        checks = [
            *configuration_result.checks,
            *self._environment_probe.inspect(
                requested_root,
                configuration_result.configuration,
            ),
            *self._sqlite_probe.inspect(configuration_result.configuration),
            DiagnosticCheck(
                name="deferred-providers",
                status=DiagnosticStatus.NOT_CONFIGURED,
                message=("Redis remains optional and deferred until shared workers are required"),
            ),
        ]
        checks.sort(key=lambda check: self._ORDER[check.name])

        configuration_failed = any(
            check.status is DiagnosticStatus.FAILED for check in configuration_result.checks
        )
        required_capability_failed = any(
            check.status is DiagnosticStatus.FAILED for check in checks
        )
        if configuration_failed:
            failure_kind = DiagnosticFailureKind.INVALID_CONFIGURATION
        elif required_capability_failed:
            failure_kind = DiagnosticFailureKind.REQUIRED_CAPABILITY
        else:
            failure_kind = DiagnosticFailureKind.NONE
        return DiagnosticReport(
            root=requested_root,
            checks=tuple(checks),
            failure_kind=failure_kind,
        )
