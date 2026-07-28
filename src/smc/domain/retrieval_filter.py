from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalRetrievalCandidate,
    lexical_candidate_sort_key,
)


class CandidateFilterDisposition(StrEnum):
    INCLUDED = "included"
    EXCLUDED = "excluded"


class CandidateFilterReasonCode(StrEnum):
    MIGRATION_TARGET_ALLOWED = "migration_target_allowed"
    PRODUCTION_ROLE_ALLOWED = "production_role_allowed"
    QUALITY_NOT_ALLOWED = "quality_not_allowed"
    ROLE_NOT_ALLOWED = "role_not_allowed"
    SAFETY_EVIDENCE_NOT_ALLOWED = "safety_evidence_not_allowed"


_EXCLUSION_REASON_CODES = frozenset(
    {
        CandidateFilterReasonCode.QUALITY_NOT_ALLOWED,
        CandidateFilterReasonCode.ROLE_NOT_ALLOWED,
        CandidateFilterReasonCode.SAFETY_EVIDENCE_NOT_ALLOWED,
    }
)


class CandidateFilterReason(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: CandidateFilterReasonCode
    values: tuple[str, ...] = Field(min_length=1)
    detail: str = Field(min_length=1)

    @field_validator("values")
    @classmethod
    def order_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(sorted(values))
        if any(not value or value.strip() != value for value in normalized):
            raise ValueError("filter reason values must be non-empty and trimmed")
        if len(set(normalized)) != len(normalized):
            raise ValueError("filter reason values must not contain duplicates")
        return normalized

    @field_validator("detail")
    @classmethod
    def validate_detail(cls, value: str) -> str:
        if value.strip() != value:
            raise ValueError("filter reason detail must not have surrounding whitespace")
        return value


class ArtifactHardFilterDecision(BaseModel):
    """Policy result before it is associated with candidate lexical evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    disposition: CandidateFilterDisposition
    reasons: tuple[CandidateFilterReason, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_reasons(self) -> ArtifactHardFilterDecision:
        if len(set(self.reasons)) != len(self.reasons):
            raise ValueError("filter reasons must not contain duplicates")
        if self.reasons != tuple(sorted(self.reasons, key=candidate_filter_reason_sort_key)):
            raise ValueError("filter reasons must use deterministic ordering")
        has_exclusion = any(reason.code in _EXCLUSION_REASON_CODES for reason in self.reasons)
        if (self.disposition is CandidateFilterDisposition.EXCLUDED) is not has_exclusion:
            raise ValueError("filter disposition must agree with its reason codes")
        return self


class RepositoryCandidateFilterDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate: LexicalRetrievalCandidate
    disposition: CandidateFilterDisposition
    reasons: tuple[CandidateFilterReason, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_reasons(self) -> RepositoryCandidateFilterDecision:
        ArtifactHardFilterDecision(
            disposition=self.disposition,
            reasons=self.reasons,
        )
        return self


class RepositoryCandidateFilterResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_outcome: CandidateGenerationOutcome
    decisions: tuple[RepositoryCandidateFilterDecision, ...] = ()

    @model_validator(mode="after")
    def validate_decisions(self) -> RepositoryCandidateFilterResult:
        if self.source_outcome is CandidateGenerationOutcome.MATCHES and not self.decisions:
            raise ValueError("matching candidate generation requires filter decisions")
        if self.source_outcome is not CandidateGenerationOutcome.MATCHES and self.decisions:
            raise ValueError("non-match candidate generation cannot have filter decisions")
        if self.decisions != tuple(sorted(self.decisions, key=candidate_filter_decision_sort_key)):
            raise ValueError("filter decisions must use deterministic candidate ordering")
        identities = tuple(decision.candidate.identity for decision in self.decisions)
        if len(set(identities)) != len(identities):
            raise ValueError("filter decisions must have unique candidate identities")
        return self


def candidate_filter_reason_sort_key(
    reason: CandidateFilterReason,
) -> tuple[str, tuple[str, ...], str]:
    return reason.code.value, reason.values, reason.detail


def candidate_filter_decision_sort_key(
    decision: RepositoryCandidateFilterDecision,
) -> tuple[str, str, str]:
    return lexical_candidate_sort_key(decision.candidate)
