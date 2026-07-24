from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StackIdentity(StrEnum):
    ANGULAR = "angular"
    SPRING = "spring"
    POSTGRESQL = "postgresql"


class StackDetectionStatus(StrEnum):
    DETECTED = "detected"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class StackEvidenceKind(StrEnum):
    MANIFEST = "manifest"
    DEPENDENCY = "dependency"
    SOURCE_CONVENTION = "source_convention"
    IMPORT = "import"
    METADATA = "metadata"
    ANNOTATION = "annotation"
    CONFIGURATION = "configuration"
    MIGRATION = "migration"
    SQL = "sql"


class StackEvidence(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: StackEvidenceKind
    code: str = Field(min_length=1)
    path: str = Field(min_length=1)
    detail: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_repository_relative_path(self) -> StackEvidence:
        parts = self.path.split("/")
        if (
            "\\" in self.path
            or self.path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValueError("evidence path must be a normalized repository-relative path")
        return self


class StackDetection(BaseModel):
    model_config = ConfigDict(frozen=True)

    stack: StackIdentity
    status: StackDetectionStatus
    evidence: tuple[StackEvidence, ...] = ()
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_detection(self) -> StackDetection:
        if self.status is StackDetectionStatus.DETECTED and not self.evidence:
            raise ValueError("positive stack detections require explicit evidence")
        if len(set(self.evidence)) != len(self.evidence):
            raise ValueError("stack detection evidence must not contain duplicates")
        return self
