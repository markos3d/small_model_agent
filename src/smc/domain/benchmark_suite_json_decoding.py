"""Closed Phase 5 result contract for decoding canonical benchmark-suite JSON bytes."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text


class BenchmarkSuiteJsonDecoderIdentity(BaseModel):
    """Stable name and version of one benchmark-suite JSON decoder contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1 = BenchmarkSuiteJsonDecoderIdentity(
    name="canonical_benchmark_suite_json_decoder",
    version=1,
)


class BenchmarkSuiteJsonDecodingOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class BenchmarkSuiteJsonDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    UNSUPPORTED_SUITE_IDENTITY = "unsupported_suite_identity"
    UNSUPPORTED_TASK_IDENTITY = "unsupported_task_identity"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class BenchmarkSuiteJsonDecodingSuccess(BaseModel):
    """One validated suite retaining its complete byte-exact canonical source document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decoder_identity: BenchmarkSuiteJsonDecoderIdentity
    outcome: BenchmarkSuiteJsonDecodingOutcome
    document_bytes: bytes = Field(strict=True)
    suite: InstanceOf[BenchmarkSuite]

    @model_validator(mode="after")
    def validate_success(self) -> BenchmarkSuiteJsonDecodingSuccess:
        if self.decoder_identity != CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1:
            raise ValueError(
                "benchmark-suite JSON decoding requires the supported decoder identity"
            )
        if self.outcome is not BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED:
            raise ValueError("benchmark-suite JSON decoding success requires the succeeded outcome")
        expected = canonical_benchmark_suite_json_text(self.suite).encode("utf-8")
        if self.document_bytes != expected:
            raise ValueError("decoded benchmark suite requires its exact canonical document bytes")
        return self


class BenchmarkSuiteJsonDecodingFailureEvidence(BaseModel):
    """Complete input bytes and, only when available, their canonical replacement."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    document_bytes: bytes = Field(strict=True)
    canonical_document_bytes: bytes | None = Field(default=None, strict=True)


class BenchmarkSuiteJsonDecodingFailure(BaseModel):
    """Closed deterministic evidence for one rejected in-memory JSON document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decoder_identity: BenchmarkSuiteJsonDecoderIdentity
    outcome: BenchmarkSuiteJsonDecodingOutcome
    reason: BenchmarkSuiteJsonDecodingFailureReason
    evidence: BenchmarkSuiteJsonDecodingFailureEvidence

    @model_validator(mode="after")
    def validate_failure(self) -> BenchmarkSuiteJsonDecodingFailure:
        if self.decoder_identity != CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1:
            raise ValueError(
                "benchmark-suite JSON decoding requires the supported decoder identity"
            )
        if self.outcome is not BenchmarkSuiteJsonDecodingOutcome.FAILED:
            raise ValueError("benchmark-suite JSON decoding failure requires the failed outcome")
        has_canonical = self.evidence.canonical_document_bytes is not None
        is_noncanonical = (
            self.reason is BenchmarkSuiteJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
        )
        if has_canonical is not is_noncanonical:
            raise ValueError("canonical replacement evidence requires a noncanonical document")
        if has_canonical and (
            self.evidence.canonical_document_bytes == self.evidence.document_bytes
        ):
            raise ValueError("noncanonical document evidence must contain different byte values")
        return self


type BenchmarkSuiteJsonDecodingResult = (
    BenchmarkSuiteJsonDecodingSuccess | BenchmarkSuiteJsonDecodingFailure
)
