from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class RelationshipKind(StrEnum):
    IMPORTS = "imports"
    DECLARES = "declares"
    USES_TEMPLATE = "uses_template"
    USES_STYLE = "uses_style"
    INJECTS = "injects"
    PERSISTS_ENTITY = "persists_entity"
    SAME_FEATURE_MODULE = "same_feature_module"


class ArtifactRelationship(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    kind: RelationshipKind
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)
