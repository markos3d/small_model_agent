"""Closed decoder results for baseline-specific contextual trace-set JSON."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_set_json import (
    ContextualTraceSetDecodedEvidence,
    canonical_contextual_decoded_evidence_json_text,
)


class ContextualTraceSetJsonDecoderIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_AGENTS_MD_TRACE_SET_JSON_DECODER_V1 = ContextualTraceSetJsonDecoderIdentity(
    name="canonical_agents_md_trace_set_json_decoder", version=1
)
CANONICAL_MANUALLY_SELECTED_FILES_TRACE_SET_JSON_DECODER_V1 = ContextualTraceSetJsonDecoderIdentity(
    name="canonical_manually_selected_files_trace_set_json_decoder", version=1
)
CANONICAL_SMC_CONTEXT_PACKET_TRACE_SET_JSON_DECODER_V1 = ContextualTraceSetJsonDecoderIdentity(
    name="canonical_smc_context_packet_trace_set_json_decoder", version=1
)


class ContextualTraceSetJsonDecodingOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ContextualTraceSetJsonDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    UNSUPPORTED_DOCUMENT_IDENTITY = "unsupported_document_identity"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class ContextualTraceSetJsonDecodingSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: ContextualTraceSetJsonDecoderIdentity
    outcome: ContextualTraceSetJsonDecodingOutcome
    document_bytes: bytes = Field(strict=True)
    evidence: ContextualTraceSetDecodedEvidence

    @model_validator(mode="after")
    def validate_success(self) -> ContextualTraceSetJsonDecodingSuccess:
        expected = contextual_trace_set_json_decoder_identity(self.evidence.baseline_identity)
        if self.decoder_identity != expected:
            raise ValueError("decoded evidence requires its baseline decoder identity")
        if self.outcome is not ContextualTraceSetJsonDecodingOutcome.SUCCEEDED:
            raise ValueError("contextual trace decoding success requires succeeded outcome")
        expected_bytes = canonical_contextual_decoded_evidence_json_text(self.evidence).encode()
        if self.document_bytes != expected_bytes:
            raise ValueError("decoded contextual evidence requires exact canonical bytes")
        return self


class ContextualTraceSetJsonDecodingFailure(BaseModel):
    """Sanitized terminal failure: rejected bytes and evidence never cross this boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    decoder_identity: ContextualTraceSetJsonDecoderIdentity
    outcome: ContextualTraceSetJsonDecodingOutcome
    reason: ContextualTraceSetJsonDecodingFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> ContextualTraceSetJsonDecodingFailure:
        if self.outcome is not ContextualTraceSetJsonDecodingOutcome.FAILED:
            raise ValueError("contextual trace decoding failure requires failed outcome")
        return self


type ContextualTraceSetJsonDecodingResult = (
    ContextualTraceSetJsonDecodingSuccess | ContextualTraceSetJsonDecodingFailure
)


def contextual_trace_set_json_decoder_identity(
    baseline: BenchmarkBaselineIdentity,
) -> ContextualTraceSetJsonDecoderIdentity:
    identities = {
        BenchmarkBaselineIdentity.AGENTS_MD: CANONICAL_AGENTS_MD_TRACE_SET_JSON_DECODER_V1,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES: (
            CANONICAL_MANUALLY_SELECTED_FILES_TRACE_SET_JSON_DECODER_V1
        ),
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET: (
            CANONICAL_SMC_CONTEXT_PACKET_TRACE_SET_JSON_DECODER_V1
        ),
    }
    try:
        return identities[baseline]
    except KeyError as error:
        raise ValueError("unsupported contextual baseline identity") from error
