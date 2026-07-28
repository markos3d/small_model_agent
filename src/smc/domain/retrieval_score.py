from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateReasonCode,
    LexicalEvidenceMatch,
    lexical_candidate_sort_key,
    lexical_evidence_match_sort_key,
)
from smc.domain.retrieval_filter import (
    CandidateFilterDisposition,
    RepositoryCandidateFilterDecision,
)


class LexicalScoreDisposition(StrEnum):
    SCORED = "scored"
    UNSCORED = "unscored"


class LexicalScoreReasonCode(StrEnum):
    HARD_FILTER_EXCLUDED = "hard_filter_excluded"
    INCLUDED_CANDIDATE_SCORED = "included_candidate_scored"


class LexicalScoreComponentCode(StrEnum):
    ARTIFACT_TARGET_MATCH = "artifact_target_match"
    FEATURE_MODULE_MATCH = "feature_module_match"
    STACK_MATCH = "stack_match"
    TASK_TEXT_MATCH = "task_text_match"


_COMPONENT_REASON_CODES = {
    LexicalScoreComponentCode.ARTIFACT_TARGET_MATCH: (
        LexicalCandidateReasonCode.ARTIFACT_TARGET_TOKEN_MATCH
    ),
    LexicalScoreComponentCode.FEATURE_MODULE_MATCH: (
        LexicalCandidateReasonCode.FEATURE_MODULE_TOKEN_MATCH
    ),
    LexicalScoreComponentCode.STACK_MATCH: LexicalCandidateReasonCode.STACK_TOKEN_MATCH,
    LexicalScoreComponentCode.TASK_TEXT_MATCH: LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH,
}


class LexicalScoreComponent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: LexicalScoreComponentCode
    source_reason: LexicalCandidateReasonCode
    matches: tuple[LexicalEvidenceMatch, ...] = Field(min_length=1)
    unit_weight: int = Field(gt=0)
    evidence_count: int = Field(gt=0)
    points: int = Field(gt=0)

    @field_validator("matches")
    @classmethod
    def order_matches(
        cls, values: tuple[LexicalEvidenceMatch, ...]
    ) -> tuple[LexicalEvidenceMatch, ...]:
        if len(set(values)) != len(values):
            raise ValueError("lexical score evidence matches must not contain duplicates")
        if values != tuple(sorted(values, key=lexical_evidence_match_sort_key)):
            raise ValueError("lexical score evidence matches must use deterministic ordering")
        return values

    @model_validator(mode="after")
    def validate_component(self) -> LexicalScoreComponent:
        if self.source_reason is not _COMPONENT_REASON_CODES[self.code]:
            raise ValueError("lexical score component must match its source reason code")
        expected_evidence_count = sum(len(match.fields) for match in self.matches)
        if self.evidence_count != expected_evidence_count:
            raise ValueError("lexical score evidence count must match its evidence fields")
        if self.points != self.unit_weight * self.evidence_count:
            raise ValueError(
                "lexical score component points must equal weight times evidence count"
            )
        return self


class LexicalScore(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total: int = Field(gt=0)
    components: tuple[LexicalScoreComponent, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_score(self) -> LexicalScore:
        if len({component.code for component in self.components}) != len(self.components):
            raise ValueError("lexical score components must have unique codes")
        if self.components != tuple(sorted(self.components, key=lexical_score_component_sort_key)):
            raise ValueError("lexical score components must use deterministic ordering")
        if self.total != sum(component.points for component in self.components):
            raise ValueError("lexical score total must equal component points")
        return self


class RepositoryCandidateLexicalScoreDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    filter_decision: RepositoryCandidateFilterDecision
    disposition: LexicalScoreDisposition
    reason: LexicalScoreReasonCode
    score: LexicalScore | None = None

    @model_validator(mode="after")
    def validate_disposition(self) -> RepositoryCandidateLexicalScoreDecision:
        excluded = self.filter_decision.disposition is CandidateFilterDisposition.EXCLUDED
        if excluded:
            if self.disposition is not LexicalScoreDisposition.UNSCORED:
                raise ValueError("excluded candidates must remain unscored")
            if self.reason is not LexicalScoreReasonCode.HARD_FILTER_EXCLUDED:
                raise ValueError("excluded candidates require the hard-filter reason")
            if self.score is not None:
                raise ValueError("excluded candidates cannot have a lexical score")
        else:
            if self.disposition is not LexicalScoreDisposition.SCORED:
                raise ValueError("included candidates must be scored")
            if self.reason is not LexicalScoreReasonCode.INCLUDED_CANDIDATE_SCORED:
                raise ValueError("included candidates require the scored reason")
            if self.score is None:
                raise ValueError("included candidates require a lexical score")
        return self


class RepositoryCandidateLexicalScoreResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_outcome: CandidateGenerationOutcome
    decisions: tuple[RepositoryCandidateLexicalScoreDecision, ...] = ()

    @model_validator(mode="after")
    def validate_decisions(self) -> RepositoryCandidateLexicalScoreResult:
        if self.source_outcome is CandidateGenerationOutcome.MATCHES and not self.decisions:
            raise ValueError("matching candidate generation requires score decisions")
        if self.source_outcome is not CandidateGenerationOutcome.MATCHES and self.decisions:
            raise ValueError("non-match candidate generation cannot have score decisions")
        if self.decisions != tuple(
            sorted(self.decisions, key=repository_candidate_lexical_score_decision_sort_key)
        ):
            raise ValueError("score decisions must use deterministic candidate ordering")
        identities = tuple(
            decision.filter_decision.candidate.identity for decision in self.decisions
        )
        if len(set(identities)) != len(identities):
            raise ValueError("score decisions must have unique candidate identities")
        return self


def lexical_score_component_sort_key(
    component: LexicalScoreComponent,
) -> tuple[str, str]:
    return component.code.value, component.source_reason.value


def repository_candidate_lexical_score_decision_sort_key(
    decision: RepositoryCandidateLexicalScoreDecision,
) -> tuple[str, str, str]:
    return lexical_candidate_sort_key(decision.filter_decision.candidate)
