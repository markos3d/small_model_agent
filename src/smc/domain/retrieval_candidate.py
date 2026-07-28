from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RetrievalCandidateSource(StrEnum):
    REPOSITORY_ARTIFACT = "repository_artifact"


class LexicalEvidenceField(StrEnum):
    PATH = "path"
    ARTIFACT_TYPE = "artifact_type"
    LANGUAGE = "language"
    SYMBOL = "symbol"


class LexicalCandidateReasonCode(StrEnum):
    TASK_TEXT_TOKEN_MATCH = "task_text_token_match"
    FEATURE_MODULE_TOKEN_MATCH = "feature_module_token_match"
    ARTIFACT_TARGET_TOKEN_MATCH = "artifact_target_token_match"
    STACK_TOKEN_MATCH = "stack_token_match"


class CandidateGenerationOutcome(StrEnum):
    MATCHES = "matches"
    EMPTY_INDEX = "empty_index"
    NO_MATCH = "no_match"


class RetrievalCandidateIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: RetrievalCandidateSource
    value: str = Field(min_length=1)

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: str) -> str:
        if value.strip() != value:
            raise ValueError("candidate identity value must not have surrounding whitespace")
        return value


class RepositoryArtifactProvenance(BaseModel):
    """Adapter-independent provenance for an indexed repository artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(min_length=1)
    artifact_type: str = Field(min_length=1)
    language: str | None = Field(default=None, min_length=1)
    symbols: tuple[str, ...] = ()

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        parts = value.split("/")
        if "\\" in value or value.startswith("/") or any(part in {"", ".", ".."} for part in parts):
            raise ValueError("candidate provenance path must be repository-relative and normalized")
        return value

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values, key=lambda value: (value.casefold(), value)))
        if any(not value or value.strip() != value for value in normalized):
            raise ValueError("candidate provenance symbols must be non-empty and trimmed")
        if len(set(normalized)) != len(normalized):
            raise ValueError("candidate provenance symbols must not contain duplicates")
        return normalized


class LexicalEvidenceMatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    term: str = Field(min_length=1)
    fields: tuple[LexicalEvidenceField, ...] = Field(min_length=1)

    @field_validator("term")
    @classmethod
    def normalize_term(cls, value: str) -> str:
        return _normalize_lexical_token(value, label="lexical evidence term")

    @field_validator("fields")
    @classmethod
    def order_fields(
        cls, values: tuple[LexicalEvidenceField, ...]
    ) -> tuple[LexicalEvidenceField, ...]:
        normalized = tuple(sorted(values, key=list(LexicalEvidenceField).index))
        if len(set(normalized)) != len(normalized):
            raise ValueError("lexical evidence fields must not contain duplicates")
        return normalized


class LexicalCandidateReason(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: LexicalCandidateReasonCode
    matches: tuple[LexicalEvidenceMatch, ...] = Field(min_length=1)
    detail: str = Field(min_length=1)

    @field_validator("matches")
    @classmethod
    def order_matches(
        cls, values: tuple[LexicalEvidenceMatch, ...]
    ) -> tuple[LexicalEvidenceMatch, ...]:
        normalized = tuple(sorted(values, key=lexical_evidence_match_sort_key))
        if len(set(normalized)) != len(normalized):
            raise ValueError("lexical evidence matches must not contain duplicates")
        return normalized

    @field_validator("detail")
    @classmethod
    def validate_detail(cls, value: str) -> str:
        if value.strip() != value:
            raise ValueError("candidate reason detail must not have surrounding whitespace")
        return value


class LexicalRetrievalCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    reasons: tuple[LexicalCandidateReason, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_reasons(self) -> LexicalRetrievalCandidate:
        if self.identity.source is not RetrievalCandidateSource.REPOSITORY_ARTIFACT:
            raise ValueError("repository artifact provenance requires repository artifact identity")
        if len(set(self.reasons)) != len(self.reasons):
            raise ValueError("candidate reasons must not contain duplicates")
        if self.reasons != tuple(sorted(self.reasons, key=lexical_reason_sort_key)):
            raise ValueError("candidate reasons must use deterministic ordering")
        return self


class LexicalCandidateGenerationResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: CandidateGenerationOutcome
    query_terms: tuple[str, ...]
    candidates: tuple[LexicalRetrievalCandidate, ...] = ()

    @field_validator("query_terms")
    @classmethod
    def normalize_query_terms(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(
            sorted(_normalize_lexical_token(value, label="query term") for value in values)
        )
        if len(set(normalized)) != len(normalized):
            raise ValueError("query terms must not contain duplicates")
        return normalized

    @model_validator(mode="after")
    def validate_outcome(self) -> LexicalCandidateGenerationResult:
        if self.outcome is CandidateGenerationOutcome.MATCHES and not self.candidates:
            raise ValueError("matches outcome requires at least one candidate")
        if self.outcome is not CandidateGenerationOutcome.MATCHES and self.candidates:
            raise ValueError("non-match outcomes cannot contain candidates")
        if self.candidates != tuple(sorted(self.candidates, key=lexical_candidate_sort_key)):
            raise ValueError("lexical candidates must use deterministic identity ordering")
        identities = tuple(candidate.identity for candidate in self.candidates)
        if len(set(identities)) != len(identities):
            raise ValueError("lexical candidates must have unique identities")
        return self


def lexical_reason_sort_key(
    reason: LexicalCandidateReason,
) -> tuple[str, tuple[tuple[str, tuple[str, ...]], ...], str]:
    return (
        reason.code.value,
        tuple(lexical_evidence_match_sort_key(match) for match in reason.matches),
        reason.detail,
    )


def lexical_evidence_match_sort_key(
    match: LexicalEvidenceMatch,
) -> tuple[str, tuple[str, ...]]:
    return match.term, tuple(field.value for field in match.fields)


def lexical_candidate_sort_key(
    candidate: LexicalRetrievalCandidate,
) -> tuple[str, str, str]:
    return (
        candidate.identity.source.value,
        candidate.identity.value,
        candidate.provenance.path,
    )


def _normalize_lexical_token(value: str, *, label: str) -> str:
    normalized = value.casefold()
    if re.fullmatch(r"[a-z0-9]+", normalized) is None:
        raise ValueError(f"{label} must be one normalized alphanumeric token")
    return normalized
