from pathlib import Path
from typing import Protocol

from smc.application.dto import (
    ConfigurationDiagnosticResult,
    DiagnosticCheck,
    DiagnosticConfiguration,
)


class ConfigurationDiagnosticPort(Protocol):
    def inspect(self, root: Path) -> ConfigurationDiagnosticResult: ...


class EnvironmentDiagnosticPort(Protocol):
    def inspect(
        self,
        root: Path,
        configuration: DiagnosticConfiguration | None,
    ) -> tuple[DiagnosticCheck, ...]: ...


class SQLiteDiagnosticPort(Protocol):
    def inspect(
        self,
        configuration: DiagnosticConfiguration | None,
    ) -> tuple[DiagnosticCheck, ...]: ...
