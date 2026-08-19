"""Canonical manual-selection manifest and baseline-input contracts."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, field_validator, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task import normalize_benchmark_artifact_paths
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess

MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES = 1_048_576
MANUAL_SELECTED_FILE_MAX_SIZE_BYTES = 2_097_152
MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES = 8_388_608


class ManualFileSelectionManifestFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_V1 = ManualFileSelectionManifestFormatIdentity(
    name="canonical_manual_file_selection_manifest", version=1
)


class ManualFileSelectionEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    repository_version: str = Field(min_length=1, strict=True)
    selected_file_paths: tuple[str, ...] = Field(min_length=1)

    @field_validator("repository_version")
    @classmethod
    def validate_revision(cls, value: str) -> str:
        if value.strip() != value or any(character.isspace() for character in value):
            raise ValueError("manual selection repository revision must contain no whitespace")
        return value

    @field_validator("selected_file_paths")
    @classmethod
    def validate_paths(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = normalize_benchmark_artifact_paths(values)
        if set(normalized) != set(values):
            raise ValueError("manual selection paths must be unique normalized paths")
        return values


class ManualFileSelectionManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ManualFileSelectionManifestFormatIdentity
    suite_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    tasks: tuple[ManualFileSelectionEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_manifest(self) -> ManualFileSelectionManifest:
        if self.format_identity != CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_V1:
            raise ValueError("manual selection manifest requires the supported identity")
        task_ids = tuple(entry.task_id for entry in self.tasks)
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("manual selection task IDs must be unique")
        if task_ids != tuple(sorted(task_ids)):
            raise ValueError("manual selection entries must use canonical task order")
        return self


def canonical_manual_file_selection_manifest_json_text(
    manifest: ManualFileSelectionManifest,
) -> str:
    value = {
        "format_identity": manifest.format_identity.model_dump(mode="json"),
        "suite_id": manifest.suite_id,
        "tasks": [
            {
                "task_id": entry.task_id,
                "repository_version": entry.repository_version,
                "selected_file_paths": list(entry.selected_file_paths),
            }
            for entry in manifest.tasks
        ],
    }
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n"


class ManualFileSelectionManifestDecoderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_DECODER_V1 = ManualFileSelectionManifestDecoderIdentity(
    name="canonical_manual_file_selection_manifest_decoder", version=1
)


class ManualFileSelectionManifestDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class ManualFileSelectionManifestDecodingSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: ManualFileSelectionManifestDecoderIdentity
    document_bytes: bytes
    manifest: ManualFileSelectionManifest

    @model_validator(mode="after")
    def validate_success(self) -> ManualFileSelectionManifestDecodingSuccess:
        if self.decoder_identity != CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_DECODER_V1:
            raise ValueError("manual selection decoding requires the supported identity")
        if (
            self.document_bytes
            != canonical_manual_file_selection_manifest_json_text(self.manifest).encode()
        ):
            raise ValueError("manual selection decoding requires canonical document bytes")
        return self


class ManualFileSelectionManifestDecodingFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: ManualFileSelectionManifestDecoderIdentity
    reason: ManualFileSelectionManifestDecodingFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> ManualFileSelectionManifestDecodingFailure:
        if self.decoder_identity != CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_DECODER_V1:
            raise ValueError("manual selection decoding requires the supported identity")
        return self


type ManualFileSelectionManifestDecodingResult = (
    ManualFileSelectionManifestDecodingSuccess | ManualFileSelectionManifestDecodingFailure
)


class ManualFileSelectionManifestLoaderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_LOADER_V1 = ManualFileSelectionManifestLoaderIdentity(
    name="canonical_manual_file_selection_manifest_loader", version=1
)


class ManualFileSelectionManifestLoadFailureReason(StrEnum):
    MISSING_FILE = "missing_file"
    NON_REGULAR_FILE = "non_regular_file"
    INACCESSIBLE_FILE = "inaccessible_file"
    FILE_TOO_LARGE = "file_too_large"
    CHANGED_DURING_READ = "changed_during_read"


class ManualFileSelectionManifestLoadSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    loader_identity: ManualFileSelectionManifestLoaderIdentity
    source_path: Path
    maximum_size_bytes: int = Field(gt=0, strict=True)
    document_bytes: bytes
    decoding_result: ManualFileSelectionManifestDecodingResult

    @model_validator(mode="after")
    def validate_success(self) -> ManualFileSelectionManifestLoadSuccess:
        if self.loader_identity != CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_LOADER_V1:
            raise ValueError("manual selection loading requires the supported identity")
        if self.maximum_size_bytes != MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES:
            raise ValueError("manual selection loading requires the canonical bound")
        if len(self.document_bytes) > self.maximum_size_bytes:
            raise ValueError("manual selection document exceeds the canonical bound")
        if (
            isinstance(self.decoding_result, ManualFileSelectionManifestDecodingSuccess)
            and self.decoding_result.document_bytes is not self.document_bytes
        ):
            raise ValueError("manual selection loader must preserve decoder bytes by identity")
        return self


class ManualFileSelectionManifestLoadFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    loader_identity: ManualFileSelectionManifestLoaderIdentity
    reason: ManualFileSelectionManifestLoadFailureReason
    source_path: Path
    maximum_size_bytes: int = Field(gt=0, strict=True)
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> ManualFileSelectionManifestLoadFailure:
        if self.loader_identity != CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_LOADER_V1:
            raise ValueError("manual selection loading requires the supported identity")
        if self.maximum_size_bytes != MANUAL_SELECTION_MANIFEST_MAX_SIZE_BYTES:
            raise ValueError("manual selection loading requires the canonical bound")
        return self


type ManualFileSelectionManifestLoadResult = (
    ManualFileSelectionManifestLoadSuccess | ManualFileSelectionManifestLoadFailure
)


class ManualSelectedFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    relative_path: str
    maximum_size_bytes: int = Field(gt=0, strict=True)
    document_bytes: bytes
    text: str

    @model_validator(mode="after")
    def validate_file(self) -> ManualSelectedFile:
        normalize_benchmark_artifact_paths((self.relative_path,))
        if self.maximum_size_bytes != MANUAL_SELECTED_FILE_MAX_SIZE_BYTES:
            raise ValueError("manual file requires the canonical per-file bound")
        if len(self.document_bytes) > self.maximum_size_bytes:
            raise ValueError("manual file exceeds the canonical bound")
        try:
            text = self.document_bytes.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("manual file bytes must be UTF-8") from error
        if text != self.text:
            raise ValueError("manual file text must exactly decode its bytes")
        return self


class ManualFilesBaselineInputPreparationFailureReason(StrEnum):
    UNSUPPORTED_BASELINE_IDENTITY = "unsupported_baseline_identity"
    INVALID_REPOSITORY_REVISION = "invalid_repository_revision"
    MANIFEST_SUITE_MISMATCH = "manifest_suite_mismatch"
    MANIFEST_TASK_COVERAGE_MISMATCH = "manifest_task_coverage_mismatch"
    MANIFEST_REPOSITORY_REVISION_MISMATCH = "manifest_repository_revision_mismatch"
    REPOSITORY_REVISION_MISMATCH = "repository_revision_mismatch"
    MISSING_INPUT = "missing_input"
    NON_REGULAR_INPUT = "non_regular_input"
    SYMLINK_INPUT = "symlink_input"
    REPOSITORY_ESCAPE = "repository_escape"
    INACCESSIBLE_INPUT = "inaccessible_input"
    INPUT_TOO_LARGE = "input_too_large"
    TOTAL_INPUT_TOO_LARGE = "total_input_too_large"
    CHANGED_DURING_READ = "changed_during_read"
    INVALID_UTF8 = "invalid_utf8"
    INCONSISTENT_SOURCE_EVIDENCE = "inconsistent_source_evidence"


class ManualFilesBaselineInputPreparationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ManualFilesBaselineInputPreparationFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1 = (
    ManualFilesBaselineInputPreparationFormatIdentity(
        name="canonical_manually_selected_files_baseline_input_preparation", version=1
    )
)


class ManualFilesBaselineInputPreparationSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ManualFilesBaselineInputPreparationFormatIdentity
    outcome: ManualFilesBaselineInputPreparationOutcome
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]
    source_manifest_load: InstanceOf[ManualFileSelectionManifestLoadSuccess]
    selected_entry: InstanceOf[ManualFileSelectionEntry]
    repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)
    selected_files: tuple[ManualSelectedFile, ...] = Field(min_length=1)
    total_size_bytes: int = Field(ge=0, strict=True)
    maximum_total_size_bytes: int = Field(gt=0, strict=True)
    baseline_input: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_success(self) -> ManualFilesBaselineInputPreparationSuccess:
        if self.format_identity != CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1:
            raise ValueError("manual baseline preparation requires the supported identity")
        if self.outcome is not ManualFilesBaselineInputPreparationOutcome.SUCCEEDED:
            raise ValueError("manual baseline preparation success requires succeeded outcome")
        if self.source_preparation.baseline_identity is not (
            BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
        ):
            raise ValueError("manual baseline input requires its baseline identity")
        if self.repository_revision != self.source_preparation.selected_task.repository_version:
            raise ValueError("manual baseline input requires the prepared revision")
        decoding = self.source_manifest_load.decoding_result
        if not isinstance(decoding, ManualFileSelectionManifestDecodingSuccess):
            raise ValueError("manual baseline input requires a decoded manifest")
        if self.selected_entry not in decoding.manifest.tasks:
            raise ValueError("manual baseline input requires a manifest task entry")
        if self.selected_entry.task_id != self.source_preparation.selected_task.task_id:
            raise ValueError("manual baseline task identity is inconsistent")
        expected_paths = self.selected_entry.selected_file_paths
        if tuple(item.relative_path for item in self.selected_files) != expected_paths:
            raise ValueError("manual baseline files must retain declared order")
        if self.maximum_total_size_bytes != MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES:
            raise ValueError("manual baseline input requires the canonical aggregate bound")
        if self.total_size_bytes != sum(len(item.document_bytes) for item in self.selected_files):
            raise ValueError("manual baseline total bytes are inconsistent")
        if self.total_size_bytes > self.maximum_total_size_bytes:
            raise ValueError("manual baseline total exceeds the canonical bound")
        if self.baseline_input != canonical_manual_files_context_json_text(self.selected_files):
            raise ValueError("manual baseline input must be the canonical context JSON")
        return self


class ManualFilesBaselineInputPreparationFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ManualFilesBaselineInputPreparationFormatIdentity
    outcome: ManualFilesBaselineInputPreparationOutcome
    reason: ManualFilesBaselineInputPreparationFailureReason
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]
    failed_relative_path: str | None = None
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> ManualFilesBaselineInputPreparationFailure:
        if self.format_identity != CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1:
            raise ValueError("manual baseline preparation requires the supported identity")
        if self.outcome is not ManualFilesBaselineInputPreparationOutcome.FAILED:
            raise ValueError("manual baseline preparation failure requires failed outcome")
        return self


def canonical_manual_files_context_json_text(files: tuple[ManualSelectedFile, ...]) -> str:
    value = {
        "selected_files": [{"path": item.relative_path, "content": item.text} for item in files]
    }
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n"


def validate_manifest_against_suite(
    manifest: ManualFileSelectionManifest,
    source_load: BenchmarkSuiteJsonLoadSuccess,
) -> ManualFilesBaselineInputPreparationFailureReason | None:
    decoding = source_load.decoding_result
    if not hasattr(decoding, "suite"):
        return ManualFilesBaselineInputPreparationFailureReason.MANIFEST_SUITE_MISMATCH
    suite = decoding.suite
    if manifest.suite_id != suite.suite_id:
        return ManualFilesBaselineInputPreparationFailureReason.MANIFEST_SUITE_MISMATCH
    if tuple(entry.task_id for entry in manifest.tasks) != tuple(
        task.task_id for task in suite.tasks
    ):
        return ManualFilesBaselineInputPreparationFailureReason.MANIFEST_TASK_COVERAGE_MISMATCH
    if tuple(entry.repository_version for entry in manifest.tasks) != tuple(
        task.repository_version for task in suite.tasks
    ):
        return (
            ManualFilesBaselineInputPreparationFailureReason.MANIFEST_REPOSITORY_REVISION_MISMATCH
        )
    return None
