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
    detail: str = Field(min_length=1)


class ArtifactClassification(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: ArtifactRole
    quality: ArtifactQuality
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: tuple[EvidenceSignal, ...] = Field(min_length=1)
    manually_overridden: bool = False
    override_source: str | None = None

    @model_validator(mode="after")
    def validate_override_provenance(self) -> "ArtifactClassification":
        if self.manually_overridden and not self.override_source:
            raise ValueError("manual classification overrides require provenance")
        if not self.manually_overridden and self.override_source:
            raise ValueError("override_source requires manually_overridden=true")
        return self


class RepositoryArtifact(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    language: str | None = None
    artifact_type: str = Field(min_length=1)
    classification: ArtifactClassification
    symbols: tuple[str, ...] = ()
