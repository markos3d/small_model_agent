"""Canonical caller-owned plan for reproducible SMC context baseline inputs."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.context_patterns import (
    ProjectStackVersion,
    normalize_project_stack_versions,
    normalize_task_intents,
)

SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES = 1_048_576
_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class SmcContextBaselinePlanFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1 = SmcContextBaselinePlanFormatIdentity(
    name="canonical_smc_context_baseline_plan", version=1
)


class SmcContextBaselinePlanEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    repository_version: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)
    task_intents: tuple[str, ...] = Field(min_length=1)
    project_stack_versions: tuple[ProjectStackVersion, ...] = Field(min_length=1)
    known_feature_modules: tuple[str, ...] = ()
    maximum_included_candidates: int = Field(gt=0, strict=True)
    maximum_tokens: int = Field(gt=0, strict=True)
    model_output_reserve_tokens: int = Field(ge=0, strict=True)

    @field_validator("task_intents")
    @classmethod
    def validate_task_intents(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = normalize_task_intents(values)
        if values != normalized:
            raise ValueError("SMC context plan task intents must use canonical order")
        return values

    @field_validator("project_stack_versions")
    @classmethod
    def validate_stack_versions(
        cls, values: tuple[ProjectStackVersion, ...]
    ) -> tuple[ProjectStackVersion, ...]:
        normalized = normalize_project_stack_versions(values)
        if values != normalized:
            raise ValueError("SMC context plan stack versions must use canonical order")
        return values

    @field_validator("known_feature_modules")
    @classmethod
    def validate_feature_modules(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if any(not value or value.strip() != value for value in values):
            raise ValueError("known feature modules must be non-empty unchanged strings")
        if len(set(values)) != len(values):
            raise ValueError("known feature modules must be unique")
        return values

    @model_validator(mode="after")
    def validate_reserve(self) -> SmcContextBaselinePlanEntry:
        if self.model_output_reserve_tokens >= self.maximum_tokens:
            raise ValueError("model output reserve must be smaller than maximum tokens")
        return self


class SmcContextBaselinePlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: SmcContextBaselinePlanFormatIdentity
    suite_id: str = Field(pattern=_IDENTIFIER_PATTERN, strict=True)
    tasks: tuple[SmcContextBaselinePlanEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_plan(self) -> SmcContextBaselinePlan:
        if self.format_identity != CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1:
            raise ValueError("SMC context plan requires the supported identity")
        task_ids = tuple(entry.task_id for entry in self.tasks)
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("SMC context plan task IDs must be unique")
        if task_ids != tuple(sorted(task_ids)):
            raise ValueError("SMC context plan entries must use canonical suite order")
        return self


def canonical_smc_context_baseline_plan_json_text(plan: SmcContextBaselinePlan) -> str:
    value = {
        "format_identity": plan.format_identity.model_dump(mode="json"),
        "suite_id": plan.suite_id,
        "tasks": [
            {
                "task_id": entry.task_id,
                "repository_version": entry.repository_version,
                "task_intents": list(entry.task_intents),
                "project_stack_versions": [
                    item.model_dump(mode="json") for item in entry.project_stack_versions
                ],
                "known_feature_modules": list(entry.known_feature_modules),
                "maximum_included_candidates": entry.maximum_included_candidates,
                "maximum_tokens": entry.maximum_tokens,
                "model_output_reserve_tokens": entry.model_output_reserve_tokens,
            }
            for entry in plan.tasks
        ],
    }
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n"


class SmcContextBaselinePlanDecoderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_SMC_CONTEXT_BASELINE_PLAN_DECODER_V1 = SmcContextBaselinePlanDecoderIdentity(
    name="canonical_smc_context_baseline_plan_decoder", version=1
)


class SmcContextBaselinePlanDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class SmcContextBaselinePlanDecodingSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: SmcContextBaselinePlanDecoderIdentity
    document_bytes: bytes
    plan: SmcContextBaselinePlan

    @model_validator(mode="after")
    def validate_success(self) -> SmcContextBaselinePlanDecodingSuccess:
        if self.decoder_identity != CANONICAL_SMC_CONTEXT_BASELINE_PLAN_DECODER_V1:
            raise ValueError("SMC context plan decoding requires the supported identity")
        if self.document_bytes != canonical_smc_context_baseline_plan_json_text(self.plan).encode():
            raise ValueError("SMC context plan decoding requires canonical bytes")
        return self


class SmcContextBaselinePlanDecodingFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: SmcContextBaselinePlanDecoderIdentity
    reason: SmcContextBaselinePlanDecodingFailureReason


type SmcContextBaselinePlanDecodingResult = (
    SmcContextBaselinePlanDecodingSuccess | SmcContextBaselinePlanDecodingFailure
)


class SmcContextBaselinePlanLoaderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_SMC_CONTEXT_BASELINE_PLAN_LOADER_V1 = SmcContextBaselinePlanLoaderIdentity(
    name="canonical_smc_context_baseline_plan_loader", version=1
)


class SmcContextBaselinePlanLoadFailureReason(StrEnum):
    MISSING_FILE = "missing_file"
    NON_REGULAR_FILE = "non_regular_file"
    INACCESSIBLE_FILE = "inaccessible_file"
    FILE_TOO_LARGE = "file_too_large"
    CHANGED_DURING_READ = "changed_during_read"


class SmcContextBaselinePlanLoadSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    loader_identity: SmcContextBaselinePlanLoaderIdentity
    source_path: Path
    maximum_size_bytes: int = Field(gt=0, strict=True)
    document_bytes: bytes
    decoding_result: SmcContextBaselinePlanDecodingResult

    @model_validator(mode="after")
    def validate_success(self) -> SmcContextBaselinePlanLoadSuccess:
        if self.loader_identity != CANONICAL_SMC_CONTEXT_BASELINE_PLAN_LOADER_V1:
            raise ValueError("SMC context plan loading requires the supported identity")
        if self.maximum_size_bytes != SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES:
            raise ValueError("SMC context plan loading requires the canonical bound")
        if len(self.document_bytes) > self.maximum_size_bytes:
            raise ValueError("SMC context plan exceeds the canonical bound")
        if (
            isinstance(self.decoding_result, SmcContextBaselinePlanDecodingSuccess)
            and self.decoding_result.document_bytes is not self.document_bytes
        ):
            raise ValueError("SMC context plan loader must preserve decoder bytes by identity")
        return self


class SmcContextBaselinePlanLoadFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    loader_identity: SmcContextBaselinePlanLoaderIdentity
    reason: SmcContextBaselinePlanLoadFailureReason
    source_path: Path
    maximum_size_bytes: int = Field(gt=0, strict=True)
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)


type SmcContextBaselinePlanLoadResult = (
    SmcContextBaselinePlanLoadSuccess | SmcContextBaselinePlanLoadFailure
)


class SmcContextBaselinePlanSuiteMismatch(StrEnum):
    SUITE = "plan_suite_mismatch"
    TASK_COVERAGE = "plan_task_coverage_mismatch"
    REPOSITORY_REVISION = "plan_repository_revision_mismatch"


def validate_smc_context_plan_against_suite(
    plan: SmcContextBaselinePlan,
    source_load: BenchmarkSuiteJsonLoadSuccess,
) -> SmcContextBaselinePlanSuiteMismatch | None:
    decoding = source_load.decoding_result
    if not hasattr(decoding, "suite") or plan.suite_id != decoding.suite.suite_id:
        return SmcContextBaselinePlanSuiteMismatch.SUITE
    if tuple(entry.task_id for entry in plan.tasks) != tuple(
        task.task_id for task in decoding.suite.tasks
    ):
        return SmcContextBaselinePlanSuiteMismatch.TASK_COVERAGE
    if tuple(entry.repository_version for entry in plan.tasks) != tuple(
        task.repository_version for task in decoding.suite.tasks
    ):
        return SmcContextBaselinePlanSuiteMismatch.REPOSITORY_REVISION
    return None
