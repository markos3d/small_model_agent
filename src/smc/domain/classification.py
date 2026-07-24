from pydantic import BaseModel, ConfigDict, Field

from smc.domain.artifact import ArtifactQuality, ArtifactRole, EvidenceSignal


class ClassificationResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: ArtifactRole
    quality: ArtifactQuality
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: tuple[EvidenceSignal, ...] = Field(min_length=1)
