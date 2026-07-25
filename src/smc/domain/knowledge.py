from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from enum import IntEnum, StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class KnowledgeKind(StrEnum):
    RULE = "rule"
    GUIDELINE = "guideline"
    ARCHITECTURE_DECISION = "architecture_decision"
    CONSTRAINT = "constraint"
    WARNING = "warning"
    DOCUMENTATION = "documentation"


class KnowledgePriority(StrEnum):
    MANDATORY = "mandatory"
    RECOMMENDED = "recommended"
    INFORMATIONAL = "informational"


class KnowledgeStatus(StrEnum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"


class KnowledgeOrigin(StrEnum):
    COMPANY = "company"
    PROJECT = "project"
    STACK = "stack"


class KnowledgePrecedence(IntEnum):
    COMPANY_MANDATORY = 1
    PROJECT_MANDATORY = 2
    ARCHITECTURE_DECISION = 3
    PROJECT_RECOMMENDED = 4
    STACK_RECOMMENDED = 5
    GUIDELINE = 6
    UNSPECIFIED = 7


class KnowledgeScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stack: tuple[str, ...] = ()
    modules: tuple[str, ...] = ()
    artifact_types: tuple[str, ...] = ()

    @field_validator("stack", "modules", "artifact_types")
    @classmethod
    def validate_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values))
        if any(not value or value.strip() != value for value in normalized):
            raise ValueError("scope values must be non-empty and have no surrounding whitespace")
        if len(set(normalized)) != len(normalized):
            raise ValueError("scope values must not contain duplicates")
        return normalized

    @model_validator(mode="after")
    def validate_selection(self) -> KnowledgeScope:
        if not (self.stack or self.modules or self.artifact_types):
            raise ValueError("scope must select at least one stack, module, or artifact type")
        return self


class KnowledgeItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    kind: KnowledgeKind
    priority: KnowledgePriority
    status: KnowledgeStatus
    origin: KnowledgeOrigin
    scope: KnowledgeScope
    tags: tuple[str, ...] = ()
    valid_from: date | None = None
    valid_until: date | None = None
    content: str = Field(min_length=1)
    source: str = Field(min_length=1)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values))
        if any(not value or value.strip() != value for value in normalized):
            raise ValueError("tags must be non-empty and have no surrounding whitespace")
        if len(set(normalized)) != len(normalized):
            raise ValueError("tags must not contain duplicates")
        return normalized

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Markdown content must not be blank")
        return value

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        parts = value.split("/")
        has_windows_drive = len(parts[0]) == 2 and parts[0][1] == ":"
        if (
            "\\" in value
            or value.startswith("/")
            or has_windows_drive
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValueError("source must be a normalized repository-relative path")
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> KnowledgeItem:
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError("valid_until must not be earlier than valid_from")
        return self


def knowledge_precedence(item: KnowledgeItem) -> KnowledgePrecedence:
    if item.origin is KnowledgeOrigin.COMPANY and item.priority is KnowledgePriority.MANDATORY:
        return KnowledgePrecedence.COMPANY_MANDATORY
    if item.origin is KnowledgeOrigin.PROJECT and item.priority is KnowledgePriority.MANDATORY:
        return KnowledgePrecedence.PROJECT_MANDATORY
    if item.kind is KnowledgeKind.ARCHITECTURE_DECISION:
        return KnowledgePrecedence.ARCHITECTURE_DECISION
    if item.origin is KnowledgeOrigin.PROJECT and item.priority is KnowledgePriority.RECOMMENDED:
        return KnowledgePrecedence.PROJECT_RECOMMENDED
    if item.origin is KnowledgeOrigin.STACK and item.priority is KnowledgePriority.RECOMMENDED:
        return KnowledgePrecedence.STACK_RECOMMENDED
    if item.kind is KnowledgeKind.GUIDELINE:
        return KnowledgePrecedence.GUIDELINE
    return KnowledgePrecedence.UNSPECIFIED


def order_knowledge_by_precedence(items: Iterable[KnowledgeItem]) -> tuple[KnowledgeItem, ...]:
    return tuple(
        sorted(
            items,
            key=lambda item: (knowledge_precedence(item), item.id, item.source),
        )
    )
