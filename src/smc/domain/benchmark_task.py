"""Closed Phase 5 contract for one evidence-scored benchmark task."""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class BenchmarkTaskFormatIdentity(BaseModel):
    """Stable name and version of one benchmark-task contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_TASK_V1 = BenchmarkTaskFormatIdentity(
    name="canonical_benchmark_task",
    version=1,
)


class BenchmarkTaskCategory(StrEnum):
    ANGULAR_COMPONENT_MODIFICATION = "angular_component_modification"
    ANGULAR_FORM = "angular_form"
    NGRX_CHANGE = "ngrx_change"
    SCSS_CHANGE = "scss_change"
    SPRING_ENDPOINT = "spring_endpoint"
    SERVICE_LAYER_MODIFICATION = "service_layer_modification"
    REPOSITORY_QUERY = "repository_query"
    POSTGRESQL_MIGRATION = "postgresql_migration"
    CROSS_STACK_FEATURE = "cross_stack_feature"
    BUG_INVESTIGATION = "bug_investigation"
    REFACTORING_PLAN = "refactoring_plan"


class BenchmarkExpectedEvidence(BaseModel):
    """Ground truth needed for retrieval metrics without prescribing code changes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    required_artifact_paths: tuple[str, ...] = Field(min_length=1)
    forbidden_artifact_paths: tuple[str, ...] = ()
    required_knowledge_ids: tuple[str, ...] = ()
    required_pattern_ids: tuple[str, ...] = ()

    @field_validator("required_artifact_paths", "forbidden_artifact_paths")
    @classmethod
    def normalize_artifact_paths(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return normalize_benchmark_artifact_paths(values)

    @field_validator("required_knowledge_ids", "required_pattern_ids")
    @classmethod
    def normalize_evidence_ids(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return normalize_benchmark_evidence_ids(values)

    @model_validator(mode="after")
    def validate_artifact_sets(self) -> BenchmarkExpectedEvidence:
        overlap = set(self.required_artifact_paths).intersection(self.forbidden_artifact_paths)
        if overlap:
            raise ValueError("benchmark artifacts cannot be both required and forbidden")
        return self


class BenchmarkTask(BaseModel):
    """One immutable repository task and its retrieval-scoring ground truth."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkTaskFormatIdentity
    task_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)
    category: BenchmarkTaskCategory
    prompt: str = Field(min_length=1)
    repository_version: str = Field(min_length=1)
    expected_evidence: BenchmarkExpectedEvidence

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        if not value.strip() or value.strip() != value:
            raise ValueError("benchmark prompt must be non-blank and trimmed")
        return value

    @field_validator("repository_version")
    @classmethod
    def validate_repository_version(cls, value: str) -> str:
        if value.strip() != value or any(character.isspace() for character in value):
            raise ValueError("repository version must be non-empty and contain no whitespace")
        return value

    @model_validator(mode="after")
    def validate_format(self) -> BenchmarkTask:
        if self.format_identity != CANONICAL_BENCHMARK_TASK_V1:
            raise ValueError("benchmark task requires the supported format identity")
        return self


def normalize_benchmark_artifact_paths(values: tuple[str, ...]) -> tuple[str, ...]:
    """Validate and deterministically order repository-relative benchmark paths."""

    normalized = tuple(sorted(values))
    for value in normalized:
        _validate_repository_relative_path(value)
    if len(set(normalized)) != len(normalized):
        raise ValueError("benchmark artifact paths must not contain duplicates")
    return normalized


def normalize_benchmark_evidence_ids(values: tuple[str, ...]) -> tuple[str, ...]:
    """Validate and deterministically order benchmark knowledge or pattern identities."""

    normalized = tuple(sorted(values))
    if any(re.fullmatch(_IDENTIFIER_PATTERN, value) is None for value in normalized):
        raise ValueError("benchmark evidence IDs must use identifier characters only")
    if len(set(normalized)) != len(normalized):
        raise ValueError("benchmark evidence IDs must not contain duplicates")
    return normalized


def _validate_repository_relative_path(value: str) -> None:
    parts = value.split("/")
    has_windows_drive = len(parts[0]) == 2 and parts[0][1] == ":"
    if (
        "\\" in value
        or value.startswith("/")
        or has_windows_drive
        or any(part in {"", ".", ".."} for part in parts)
    ):
        raise ValueError("benchmark artifact paths must be normalized repository-relative paths")
