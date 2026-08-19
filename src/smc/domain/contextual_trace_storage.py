"""Closed persistence-neutral results for contextual trace-set documents."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_set import (
    ContextualBaselineTraceSet,
    validate_canonical_contextual_baseline_trace_set,
)
from smc.domain.contextual_baseline_trace_set_json_decoding import (
    ContextualTraceSetJsonDecodingSuccess,
)


class ContextualTraceStorageFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1 = ContextualTraceStorageFormatIdentity(
    name="canonical_contextual_trace_storage", version=1
)


class ContextualTraceStorageOutcome(StrEnum):
    STORED = "stored"
    FOUND = "found"
    NOT_FOUND = "not_found"
    FAILED = "failed"


class ContextualTraceStorageFailureReason(StrEnum):
    ALREADY_EXISTS = "already_exists"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    INVALID_STORED_EVIDENCE = "invalid_stored_evidence"


class ContextualTraceSetStored(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualTraceStorageFormatIdentity
    outcome: ContextualTraceStorageOutcome
    source_trace_set: InstanceOf[ContextualBaselineTraceSet]

    @model_validator(mode="after")
    def validate_result(self) -> ContextualTraceSetStored:
        _validate_format(self.format_identity)
        if self.outcome is not ContextualTraceStorageOutcome.STORED:
            raise ValueError("contextual trace storage requires the stored outcome")
        validate_canonical_contextual_baseline_trace_set(self.source_trace_set)
        return self


class ContextualTraceSetFound(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualTraceStorageFormatIdentity
    outcome: ContextualTraceStorageOutcome
    baseline_identity: BenchmarkBaselineIdentity
    source_decoding: InstanceOf[ContextualTraceSetJsonDecodingSuccess]

    @property
    def run_id(self) -> str:
        return self.source_decoding.evidence.run_id

    @model_validator(mode="after")
    def validate_result(self) -> ContextualTraceSetFound:
        _validate_format(self.format_identity)
        _validate_contextual_baseline(self.baseline_identity)
        if self.outcome is not ContextualTraceStorageOutcome.FOUND:
            raise ValueError("contextual trace storage requires the found outcome")
        if self.source_decoding.evidence.baseline_identity is not self.baseline_identity:
            raise ValueError("stored contextual evidence requires exact baseline continuity")
        return self


class ContextualTraceSetNotFound(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualTraceStorageFormatIdentity
    outcome: ContextualTraceStorageOutcome
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)

    @model_validator(mode="after")
    def validate_result(self) -> ContextualTraceSetNotFound:
        _validate_format(self.format_identity)
        _validate_contextual_baseline(self.baseline_identity)
        if self.outcome is not ContextualTraceStorageOutcome.NOT_FOUND:
            raise ValueError("contextual trace storage requires the not_found outcome")
        return self


class ContextualTraceStorageFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualTraceStorageFormatIdentity
    outcome: ContextualTraceStorageOutcome
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    reason: ContextualTraceStorageFailureReason

    @model_validator(mode="after")
    def validate_result(self) -> ContextualTraceStorageFailure:
        _validate_format(self.format_identity)
        _validate_contextual_baseline(self.baseline_identity)
        if self.outcome is not ContextualTraceStorageOutcome.FAILED:
            raise ValueError("contextual trace storage failure requires failed outcome")
        return self


type ContextualTraceStoreResult = ContextualTraceSetStored | ContextualTraceStorageFailure
type ContextualTraceLookupResult = (
    ContextualTraceSetFound | ContextualTraceSetNotFound | ContextualTraceStorageFailure
)


def validate_contextual_storage_baseline(baseline: BenchmarkBaselineIdentity) -> None:
    _validate_contextual_baseline(baseline)


def _validate_format(identity: ContextualTraceStorageFormatIdentity) -> None:
    if identity != CANONICAL_CONTEXTUAL_TRACE_STORAGE_V1:
        raise ValueError("contextual trace storage requires its supported identity")


def _validate_contextual_baseline(baseline: BenchmarkBaselineIdentity) -> None:
    if baseline not in {
        BenchmarkBaselineIdentity.AGENTS_MD,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    }:
        raise ValueError("contextual trace storage requires baseline B, C, or D")
