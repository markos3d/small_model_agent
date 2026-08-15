"""Closed Phase 5 result contract for loading one canonical benchmark-suite JSON file."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingResult


class BenchmarkSuiteJsonLoaderIdentity(BaseModel):
    """Stable name and version of the explicit-path filesystem loader contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1 = BenchmarkSuiteJsonLoaderIdentity(
    name="canonical_benchmark_suite_json_loader",
    version=1,
)
CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES = 2 * 1024 * 1024


class BenchmarkSuiteJsonLoadOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class BenchmarkSuiteJsonLoadFailureReason(StrEnum):
    MISSING_FILE = "missing_file"
    NON_REGULAR_FILE = "non_regular_file"
    INACCESSIBLE_FILE = "inaccessible_file"
    CHANGED_DURING_READ = "changed_during_read"
    FILE_TOO_LARGE = "file_too_large"


class BenchmarkSuiteJsonLoadSuccess(BaseModel):
    """One stable raw-byte read retaining the complete unchanged decoder result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    loader_identity: BenchmarkSuiteJsonLoaderIdentity
    outcome: BenchmarkSuiteJsonLoadOutcome
    source_path: InstanceOf[Path]
    maximum_size_bytes: int = Field(gt=0, strict=True)
    document_bytes: bytes = Field(strict=True)
    decoding_result: BenchmarkSuiteJsonDecodingResult

    @model_validator(mode="after")
    def validate_success(self) -> BenchmarkSuiteJsonLoadSuccess:
        _validate_common_evidence(
            self.loader_identity,
            self.outcome,
            self.source_path,
            self.maximum_size_bytes,
            BenchmarkSuiteJsonLoadOutcome.SUCCEEDED,
        )
        if self.document_bytes != _decoding_document_bytes(self.decoding_result):
            raise ValueError("loaded bytes must equal the decoder result byte evidence")
        if len(self.document_bytes) > self.maximum_size_bytes:
            raise ValueError("loaded benchmark-suite JSON exceeds the supported size limit")
        return self


class BenchmarkSuiteJsonLoadFailureEvidence(BaseModel):
    """Deterministic path, size, and bytes available at a failed filesystem boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_path: InstanceOf[Path]
    maximum_size_bytes: int = Field(gt=0, strict=True)
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)
    bytes_read: bytes | None = Field(default=None, strict=True)


class BenchmarkSuiteJsonLoadFailure(BaseModel):
    """Closed failure evidence without host-specific exception details."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    loader_identity: BenchmarkSuiteJsonLoaderIdentity
    outcome: BenchmarkSuiteJsonLoadOutcome
    reason: BenchmarkSuiteJsonLoadFailureReason
    evidence: BenchmarkSuiteJsonLoadFailureEvidence

    @model_validator(mode="after")
    def validate_failure(self) -> BenchmarkSuiteJsonLoadFailure:
        _validate_common_evidence(
            self.loader_identity,
            self.outcome,
            self.evidence.source_path,
            self.evidence.maximum_size_bytes,
            BenchmarkSuiteJsonLoadOutcome.FAILED,
        )
        observed_size = self.evidence.observed_size_bytes
        bytes_read = self.evidence.bytes_read
        if self.reason is BenchmarkSuiteJsonLoadFailureReason.FILE_TOO_LARGE:
            if observed_size is None or observed_size <= self.evidence.maximum_size_bytes:
                raise ValueError("oversized benchmark-suite JSON requires its observed size")
            if bytes_read is not None:
                raise ValueError("oversized benchmark-suite JSON is not read")
        elif self.reason is BenchmarkSuiteJsonLoadFailureReason.CHANGED_DURING_READ:
            if bytes_read is None:
                raise ValueError("changed benchmark-suite JSON requires the bytes that were read")
        elif bytes_read is not None:
            raise ValueError("unread benchmark-suite JSON failures cannot contain document bytes")
        return self


type BenchmarkSuiteJsonLoadResult = BenchmarkSuiteJsonLoadSuccess | BenchmarkSuiteJsonLoadFailure


def _validate_common_evidence(
    loader_identity: BenchmarkSuiteJsonLoaderIdentity,
    outcome: BenchmarkSuiteJsonLoadOutcome,
    source_path: Path,
    maximum_size_bytes: int,
    expected_outcome: BenchmarkSuiteJsonLoadOutcome,
) -> None:
    if loader_identity != CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1:
        raise ValueError("benchmark-suite JSON loading requires the supported loader identity")
    if outcome is not expected_outcome:
        raise ValueError(f"benchmark-suite JSON load requires the {expected_outcome.value} outcome")
    if not source_path.is_absolute():
        raise ValueError("benchmark-suite JSON loading requires an absolute source path")
    if maximum_size_bytes != CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES:
        raise ValueError("benchmark-suite JSON loading requires the supported size limit")


def _decoding_document_bytes(result: BenchmarkSuiteJsonDecodingResult) -> bytes:
    if hasattr(result, "document_bytes"):
        return result.document_bytes
    return result.evidence.document_bytes
