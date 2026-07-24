from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    OverrideProvenance,
)

CLASSIFICATION_OVERRIDE_PATH = ".smc/classifications.yaml"


class ClassificationOverride(BaseModel):
    """Validated in-memory representation of an entry from the future override file."""

    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1)
    role: ArtifactRole | None = None
    quality: ArtifactQuality | None = None
    provenance: OverrideProvenance

    @model_validator(mode="after")
    def validate_override(self) -> "ClassificationOverride":
        parts = self.path.split("/")
        if (
            "\\" in self.path
            or self.path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValueError("override path must be a normalized repository-relative path")
        if self.role is None and self.quality is None:
            raise ValueError("classification override must set role or quality")
        if self.role is ArtifactRole.UNKNOWN and self.quality in {
            ArtifactQuality.APPROVED,
            ArtifactQuality.APPROVED_CANDIDATE,
        }:
            raise ValueError("override cannot approve an artifact with unknown role")
        if (
            self.role
            in {
                ArtifactRole.TEST,
                ArtifactRole.MOCK,
                ArtifactRole.DEMO,
                ArtifactRole.STORYBOOK,
                ArtifactRole.GENERATED,
            }
            and self.quality is ArtifactQuality.APPROVED_CANDIDATE
        ):
            raise ValueError("unsafe roles cannot be approved production-pattern candidates")
        return self


class ClassifiedSource(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1)
    classification: ArtifactClassification

    @model_validator(mode="after")
    def validate_evidence_paths(self) -> "ClassifiedSource":
        parts = self.path.split("/")
        if (
            "\\" in self.path
            or self.path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValueError("classified source path must be repository-relative and normalized")
        if any(reason.path != self.path for reason in self.classification.reasons):
            raise ValueError("classification evidence path must match classified source path")
        return self
