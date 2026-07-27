from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from smc.domain.artifact import ArtifactRole

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class AntiPatternMatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    artifact_roles: tuple[ArtifactRole, ...] = Field(min_length=1)
    indicators: tuple[str, ...] = Field(min_length=1)

    @field_validator("artifact_roles")
    @classmethod
    def validate_artifact_roles(
        cls,
        values: tuple[ArtifactRole, ...],
    ) -> tuple[ArtifactRole, ...]:
        normalized = tuple(sorted(values, key=lambda value: value.value))
        if len(set(normalized)) != len(normalized):
            raise ValueError("artifact_roles must not contain duplicates")
        return normalized

    @field_validator("indicators")
    @classmethod
    def validate_indicators(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values))
        if any(not _is_identifier(value) for value in normalized):
            raise ValueError("indicators must use identifier characters only")
        if len(set(normalized)) != len(normalized):
            raise ValueError("indicators must not contain duplicates")
        return normalized


class AntiPatternAction(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    retrieval: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)
    review: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)


class AntiPattern(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)
    kind: Literal["anti_pattern"]
    severity: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)
    match: AntiPatternMatch
    message: str = Field(min_length=1)
    action: AntiPatternAction

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        if not value.strip() or value.strip() != value:
            raise ValueError("message must be non-empty and have no surrounding whitespace")
        return value


def _is_identifier(value: str) -> bool:
    return bool(value) and all(
        character.isascii() and (character.isalnum() or character in {"_", ".", "-"})
        for character in value
    )
