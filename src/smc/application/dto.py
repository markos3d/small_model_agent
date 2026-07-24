from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class InitializeRequest:
    root: Path


@dataclass(frozen=True)
class InitializeResult:
    root: Path
    created: tuple[str, ...]
    existing: tuple[str, ...]


@dataclass(frozen=True)
class DiagnosticCheck:
    name: str
    status: str
    message: str
    corrective_action: str | None = None


@dataclass(frozen=True)
class DiagnosticReport:
    root: Path
    checks: tuple[DiagnosticCheck, ...]

    @property
    def healthy(self) -> bool:
        return all(check.status != "failed" for check in self.checks)
