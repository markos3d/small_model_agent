from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from smc.domain.knowledge import KnowledgeItem
from smc.domain.parser import ParserWarning
from smc.domain.pattern import Pattern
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
    status: "DiagnosticStatus"
    message: str
    corrective_action: str | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.message:
            raise ValueError("diagnostic checks require a stable name and message")
        if self.status is DiagnosticStatus.FAILED and not self.corrective_action:
            raise ValueError("failed diagnostic checks require a corrective action")


class DiagnosticStatus(StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    NOT_CONFIGURED = "not_configured"
    FAILED = "failed"


class DiagnosticFailureKind(StrEnum):
    NONE = "none"
    INVALID_CONFIGURATION = "invalid_configuration"
    REQUIRED_CAPABILITY = "required_capability"


@dataclass(frozen=True)
class DiagnosticConfiguration:
    project_root: Path
    sqlite_path: Path
    benchmark_traces_path: Path
    stacks: tuple[str, ...]
    max_file_size_bytes: int
    allow_internal_symlinks: bool


@dataclass(frozen=True)
class ConfigurationDiagnosticResult:
    checks: tuple[DiagnosticCheck, ...]
    configuration: DiagnosticConfiguration | None


@dataclass(frozen=True)
class DiagnosticReport:
    root: Path
    checks: tuple[DiagnosticCheck, ...]
    failure_kind: DiagnosticFailureKind

    @property
    def healthy(self) -> bool:
        return self.failure_kind is DiagnosticFailureKind.NONE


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


@dataclass(frozen=True)
class KnowledgeValidationResult:
    items: tuple[KnowledgeItem, ...]
    counts_by_kind: dict[str, int]
    counts_by_status: dict[str, int]


@dataclass(frozen=True)
class KnowledgeListResult:
    items: tuple[KnowledgeItem, ...]
    counts_by_kind: dict[str, int]
    counts_by_status: dict[str, int]


@dataclass(frozen=True)
class PatternValidationResult:
    patterns: tuple[Pattern, ...]
    counts_by_status: dict[str, int]


@dataclass(frozen=True)
class PatternListResult:
    patterns: tuple[Pattern, ...]
    counts_by_status: dict[str, int]
