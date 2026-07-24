from dataclasses import dataclass
from pathlib import Path

from smc.domain.parser import ParserWarning
from smc.domain.scan import ScanStatus
from smc.domain.stack import StackDetection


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


@dataclass(frozen=True)
class AnalyzeResult:
    repository_id: str
    scan_id: str
    scan_status: ScanStatus
    stacks: tuple[StackDetection, ...]
    artifacts_by_role: dict[str, int]
    artifacts_by_quality: dict[str, int]
    relationship_count: int
    fingerprint_counts: dict[str, int]
    parser_warnings: tuple[ParserWarning, ...]
    skipped_sources: tuple[dict[str, object], ...]
    exported_manifest_paths: tuple[str, ...]
