"""Closed Phase 5 result contract for decoding canonical trace-set JSON bytes."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from smc.domain.user_prompt_only_trace_set_json import (
    canonical_user_prompt_only_trace_set_json_text,
)


class UserPromptOnlyTraceSetJsonDecoderIdentity(BaseModel):
    """Stable name and version of one trace-set JSON decoder contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1 = UserPromptOnlyTraceSetJsonDecoderIdentity(
    name="canonical_user_prompt_only_trace_set_json_decoder",
    version=1,
)


class UserPromptOnlyTraceSetJsonDecodingOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UserPromptOnlyTraceSetJsonDecodingFailureReason(StrEnum):
    UTF8_BOM_NOT_ALLOWED = "utf8_bom_not_allowed"
    MALFORMED_UTF8 = "malformed_utf8"
    MALFORMED_JSON = "malformed_json"
    DUPLICATE_JSON_OBJECT_KEY = "duplicate_json_object_key"
    UNSUPPORTED_DOCUMENT_IDENTITY = "unsupported_document_identity"
    SCHEMA_VALIDATION_FAILED = "schema_validation_failed"
    NONCANONICAL_DOCUMENT = "noncanonical_document"


class UserPromptOnlyTraceSetJsonDecodingSuccess(BaseModel):
    """One validated connected trace set retaining its exact canonical source bytes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decoder_identity: UserPromptOnlyTraceSetJsonDecoderIdentity
    outcome: UserPromptOnlyTraceSetJsonDecodingOutcome
    document_bytes: bytes = Field(strict=True)
    trace_set: InstanceOf[UserPromptOnlyTraceSet]

    @model_validator(mode="after")
    def validate_success(self) -> UserPromptOnlyTraceSetJsonDecodingSuccess:
        if self.decoder_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1:
            raise ValueError("trace-set JSON decoding requires the supported decoder identity")
        if self.outcome is not UserPromptOnlyTraceSetJsonDecodingOutcome.SUCCEEDED:
            raise ValueError("trace-set JSON decoding success requires the succeeded outcome")
        expected = canonical_user_prompt_only_trace_set_json_text(self.trace_set).encode("utf-8")
        if self.document_bytes != expected:
            raise ValueError("decoded trace set requires its exact canonical document bytes")
        return self


class UserPromptOnlyTraceSetJsonDecodingFailureEvidence(BaseModel):
    """Complete input bytes and, only when available, their canonical replacement."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    document_bytes: bytes = Field(strict=True)
    canonical_document_bytes: bytes | None = Field(default=None, strict=True)


class UserPromptOnlyTraceSetJsonDecodingFailure(BaseModel):
    """Closed deterministic evidence for one rejected in-memory JSON document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decoder_identity: UserPromptOnlyTraceSetJsonDecoderIdentity
    outcome: UserPromptOnlyTraceSetJsonDecodingOutcome
    reason: UserPromptOnlyTraceSetJsonDecodingFailureReason
    evidence: UserPromptOnlyTraceSetJsonDecodingFailureEvidence

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyTraceSetJsonDecodingFailure:
        if self.decoder_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1:
            raise ValueError("trace-set JSON decoding requires the supported decoder identity")
        if self.outcome is not UserPromptOnlyTraceSetJsonDecodingOutcome.FAILED:
            raise ValueError("trace-set JSON decoding failure requires the failed outcome")
        has_canonical = self.evidence.canonical_document_bytes is not None
        is_noncanonical = (
            self.reason is UserPromptOnlyTraceSetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
        )
        if has_canonical is not is_noncanonical:
            raise ValueError("canonical replacement evidence requires a noncanonical document")
        if has_canonical and (
            self.evidence.canonical_document_bytes == self.evidence.document_bytes
        ):
            raise ValueError("noncanonical document evidence must contain different byte values")
        return self


type UserPromptOnlyTraceSetJsonDecodingResult = (
    UserPromptOnlyTraceSetJsonDecodingSuccess | UserPromptOnlyTraceSetJsonDecodingFailure
)
