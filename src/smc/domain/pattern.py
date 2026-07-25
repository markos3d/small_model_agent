from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class PatternStatus(StrEnum):
    APPROVED = "approved"
    CANDIDATE = "candidate"
    DEPRECATED = "deprecated"
    FORBIDDEN = "forbidden"


class PatternQuality(StrEnum):
    PRODUCTION = "production"


class PatternProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    repository: str = Field(min_length=1)
    commit: str = Field(min_length=1)

    @field_validator("repository", "commit")
    @classmethod
    def validate_values(cls, value: str) -> str:
        if value.strip() != value or any(character.isspace() for character in value):
            raise ValueError("provenance values must be non-empty and contain no whitespace")
        return value


class Pattern(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)
    name: str = Field(min_length=1)
    status: PatternStatus
    quality: PatternQuality
    intents: tuple[str, ...] = Field(min_length=1)
    stack: dict[str, str] = Field(min_length=1)
    source: PatternProvenance
    allowed_copy: tuple[str, ...] = Field(min_length=1)
    prohibited_copy: tuple[str, ...] = Field(min_length=1)
    constraints: tuple[str, ...] = Field(min_length=1)
    valid_from: date | None = None
    valid_until: date | None = None
    replacement_id: str | None = Field(default=None, min_length=1, pattern=_IDENTIFIER_PATTERN)
    metadata_path: str = Field(min_length=1)
    source_paths: tuple[str, ...] = ()

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value.strip() or value.strip() != value:
            raise ValueError("name must be non-empty and have no surrounding whitespace")
        return value

    @field_validator("intents", "allowed_copy", "prohibited_copy", "constraints")
    @classmethod
    def validate_identifiers(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values))
        if any(not value or value.strip() != value for value in normalized):
            raise ValueError("values must be non-empty and have no surrounding whitespace")
        if any(not _is_identifier(value) for value in normalized):
            raise ValueError("values must use identifier characters only")
        if len(set(normalized)) != len(normalized):
            raise ValueError("values must not contain duplicates")
        return normalized

    @field_validator("stack")
    @classmethod
    def validate_stack(cls, values: dict[str, str]) -> dict[str, str]:
        normalized: dict[str, str] = {}
        for name, constraint in sorted(values.items()):
            if not _is_identifier(name):
                raise ValueError("stack names must use identifier characters only")
            if not constraint or constraint.strip() != constraint:
                raise ValueError(
                    "stack version constraints must be non-empty and have no surrounding whitespace"
                )
            normalized[name] = constraint
        return normalized

    @field_validator("metadata_path")
    @classmethod
    def validate_metadata_path(cls, value: str) -> str:
        _validate_repository_path(value, expected_name="pattern.yaml")
        return value

    @field_validator("source_paths")
    @classmethod
    def validate_source_paths(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values))
        for value in normalized:
            _validate_repository_path(value)
        if len(set(normalized)) != len(normalized):
            raise ValueError("source_paths must not contain duplicates")
        return normalized

    @model_validator(mode="after")
    def validate_copy_policy(self) -> Pattern:
        overlap = sorted(set(self.allowed_copy).intersection(self.prohibited_copy))
        if overlap:
            raise ValueError(
                "copy elements cannot be both allowed and prohibited: " + ", ".join(overlap)
            )
        if "mock_data" not in self.prohibited_copy:
            raise ValueError("prohibited_copy must include mock_data")
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError("valid_until must not be earlier than valid_from")
        return self


def _is_identifier(value: str) -> bool:
    return bool(value) and all(
        character.isascii() and (character.isalnum() or character in {"_", ".", "-"})
        for character in value
    )


def _validate_repository_path(value: str, *, expected_name: str | None = None) -> None:
    parts = value.split("/")
    has_windows_drive = len(parts[0]) == 2 and parts[0][1] == ":"
    if (
        "\\" in value
        or value.startswith("/")
        or has_windows_drive
        or any(part in {"", ".", ".."} for part in parts)
    ):
        raise ValueError("path must be a normalized repository-relative path")
    if expected_name is not None and parts[-1] != expected_name:
        raise ValueError(f"path must name {expected_name}")
