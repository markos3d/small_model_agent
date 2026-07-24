from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.artifact import _validate_repository_relative_path
from smc.domain.parser import ParserWarning
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot
from smc.domain.stack import StackDetection

MANIFEST_SCHEMA_VERSION = 1


class SkippedSourceReport(BaseModel):
    """Repository-relative explanation for a source omitted from a scan."""

    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    detail: str = Field(min_length=1)
    size_bytes: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_path(self) -> SkippedSourceReport:
        _validate_repository_relative_path(self.path, label="skipped source path")
        return self


class RepositoryAnalysisExport(BaseModel):
    """All explicitly supplied state needed to create Phase 1 manifests."""

    model_config = ConfigDict(frozen=True)

    repository: RepositoryDescriptor
    snapshot: RepositoryScanSnapshot
    stacks: tuple[StackDetection, ...] = ()
    parser_warnings: tuple[ParserWarning, ...] = ()
    skipped_sources: tuple[SkippedSourceReport, ...] = ()

    @model_validator(mode="after")
    def validate_identity_and_stacks(self) -> RepositoryAnalysisExport:
        if self.repository.id != self.snapshot.scan.repository_id:
            raise ValueError("repository identity must match the scan repository identity")
        stack_names = [detection.stack for detection in self.stacks]
        if len(set(stack_names)) != len(stack_names):
            raise ValueError("each stack may appear at most once in an export")
        return self
