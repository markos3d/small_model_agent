from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ArtifactRole(StrEnum):
    PRODUCTION = "production"
    TEST = "test"
    MOCK = "mock"
    DEMO = "demo"
    STORYBOOK = "storybook"
    GENERATED = "generated"
    MIGRATION = "migration"
    CONFIGURATION = "configuration"
    DOCUMENTATION = "documentation"
    UNKNOWN = "unknown"


class ArtifactQuality(StrEnum):
    APPROVED = "approved"
    APPROVED_CANDIDATE = "approved_candidate"
    NEUTRAL = "neutral"
    DISCOURAGED = "discouraged"
    FORBIDDEN = "forbidden"
    UNKNOWN = "unknown"


class EvidenceSignal(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str = Field(min_length=1)
    path: str = Field(min_length=1)
    detail: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_repository_relative_path(self) -> "EvidenceSignal":
        _validate_repository_relative_path(self.path, label="evidence path")
        return self


class OverrideProvenance(BaseModel):
    """Human-visible origin and rationale for a manual classification decision."""

    model_config = ConfigDict(frozen=True)

    source: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    author: str | None = Field(default=None, min_length=1)


class ArtifactClassification(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: ArtifactRole
    quality: ArtifactQuality
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: tuple[EvidenceSignal, ...] = Field(min_length=1)
    override_provenance: OverrideProvenance | None = None

    @model_validator(mode="after")
    def validate_consistency(self) -> "ArtifactClassification":
        if len(set(self.reasons)) != len(self.reasons):
            raise ValueError("classification reasons must not contain duplicates")
        has_override_reasons = any(
            reason.code.startswith("manual_override_") for reason in self.reasons
        )
        if has_override_reasons is not (self.override_provenance is not None):
            raise ValueError(
                "manual classification overrides require visible provenance and reasons"
            )
        if self.role is ArtifactRole.UNKNOWN and self.quality in {
            ArtifactQuality.APPROVED,
            ArtifactQuality.APPROVED_CANDIDATE,
        }:
            raise ValueError("unknown role cannot have approved quality")
        return self


class RepositoryArtifact(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    language: str | None = None
    artifact_type: str = Field(min_length=1)
    classification: ArtifactClassification
    symbols: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_paths(self) -> "RepositoryArtifact":
        _validate_repository_relative_path(self.path, label="artifact path")
        if any(reason.path != self.path for reason in self.classification.reasons):
            raise ValueError("classification evidence path must match artifact path")
        return self


def _validate_repository_relative_path(path: str, *, label: str) -> None:
    parts = path.split("/")
    if "\\" in path or path.startswith("/") or any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"{label} must be a normalized repository-relative path")
