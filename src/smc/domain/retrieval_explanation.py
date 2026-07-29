from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.retrieval_candidate import RetrievalCandidateIdentity
from smc.domain.retrieval_rank import (
    LexicalRankDisposition,
    RepositoryCandidateLexicalRankDecision,
)
from smc.domain.retrieval_trace import (
    RepositoryCandidateRetrievalTrace,
    RetrievalTraceOutcomeCode,
    RetrievalTraceStageCode,
    RetrievalTraceStageDecision,
)


class RetrievalExplanationOutputCode(StrEnum):
    RANKED_INCLUDED_CANDIDATE = "ranked_included_candidate"
    EXCLUDED_CANDIDATE = "excluded_candidate"


class RetrievalExplanationReasonCode(StrEnum):
    LEXICAL_RANK_PRESERVED = "lexical_rank_preserved"
    HARD_FILTER_EXCLUSION_PRESERVED = "hard_filter_exclusion_preserved"


class RetrievalFailureOutcomeCode(StrEnum):
    FAILED = "failed"


class RetrievalFailureCode(StrEnum):
    INVALID_RETRIEVAL_INPUT = "invalid_retrieval_input"
    INCONSISTENT_RETRIEVAL_EVIDENCE = "inconsistent_retrieval_evidence"


class RetrievalFailureReasonCode(StrEnum):
    TASK_TEXT_INVALID = "task_text_invalid"
    INDEXED_ARTIFACT_IDENTITIES_NOT_UNIQUE = "indexed_artifact_identities_not_unique"
    CANDIDATE_ARTIFACT_MISSING = "candidate_artifact_missing"
    CANDIDATE_PROVENANCE_MISMATCH = "candidate_provenance_mismatch"


_FAILURE_REASON_CONTRACT = {
    RetrievalFailureReasonCode.TASK_TEXT_INVALID: (
        RetrievalFailureCode.INVALID_RETRIEVAL_INPUT,
        RetrievalTraceStageCode.TASK_CLASSIFICATION,
        "task input did not satisfy the deterministic retrieval contract",
    ),
    RetrievalFailureReasonCode.INDEXED_ARTIFACT_IDENTITIES_NOT_UNIQUE: (
        RetrievalFailureCode.INVALID_RETRIEVAL_INPUT,
        RetrievalTraceStageCode.LEXICAL_CANDIDATE_GENERATION,
        "indexed repository artifacts did not have unique identities",
    ),
    RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING: (
        RetrievalFailureCode.INCONSISTENT_RETRIEVAL_EVIDENCE,
        RetrievalTraceStageCode.REPOSITORY_CANDIDATE_HARD_FILTERING,
        "candidate identity did not resolve to an indexed repository artifact",
    ),
    RetrievalFailureReasonCode.CANDIDATE_PROVENANCE_MISMATCH: (
        RetrievalFailureCode.INCONSISTENT_RETRIEVAL_EVIDENCE,
        RetrievalTraceStageCode.REPOSITORY_CANDIDATE_HARD_FILTERING,
        "candidate provenance did not match the indexed repository artifact",
    ),
}

_REASONS_REQUIRING_EVIDENCE = frozenset(
    {
        RetrievalFailureReasonCode.INDEXED_ARTIFACT_IDENTITIES_NOT_UNIQUE,
        RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
        RetrievalFailureReasonCode.CANDIDATE_PROVENANCE_MISMATCH,
    }
)


class RepositoryCandidateRetrievalFailureEvidence(BaseModel):
    """Safe structured evidence for one deterministic retrieval failure."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate_identity: RetrievalCandidateIdentity
    repository_relative_paths: tuple[str, ...] = Field(min_length=1)

    @field_validator("repository_relative_paths")
    @classmethod
    def validate_paths(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        for value in values:
            parts = value.split("/")
            if (
                "\\" in value
                or ":" in value
                or value.startswith("/")
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise ValueError(
                    "failure evidence paths must be normalized repository-relative paths"
                )
        if len(set(values)) != len(values):
            raise ValueError("failure evidence paths must not contain duplicates")
        if values != tuple(sorted(values)):
            raise ValueError("failure evidence paths must use deterministic ordering")
        return values


class RepositoryCandidateRetrievalFailure(BaseModel):
    """Canonical safe output for a deterministic retrieval boundary failure."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: RetrievalFailureOutcomeCode
    failure: RetrievalFailureCode
    stage: RetrievalTraceStageCode
    reason: RetrievalFailureReasonCode
    explanation: str = Field(min_length=1)
    evidence: RepositoryCandidateRetrievalFailureEvidence | None = None

    @model_validator(mode="after")
    def validate_failure(self) -> RepositoryCandidateRetrievalFailure:
        expected_failure, expected_stage, expected_explanation = _FAILURE_REASON_CONTRACT[
            self.reason
        ]
        if (
            self.failure is not expected_failure
            or self.stage is not expected_stage
            or self.explanation != expected_explanation
        ):
            raise ValueError("retrieval failure output must use the canonical reason contract")
        if (self.evidence is not None) is not (self.reason in _REASONS_REQUIRING_EVIDENCE):
            raise ValueError("retrieval failure evidence must agree with the failure reason")
        return self


class RepositoryCandidateExplanationOutput(BaseModel):
    """One complete rank decision exposed in an explanation output view."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    output: RetrievalExplanationOutputCode
    reason: RetrievalExplanationReasonCode
    decision: RepositoryCandidateLexicalRankDecision

    @model_validator(mode="after")
    def validate_output(self) -> RepositoryCandidateExplanationOutput:
        if self.decision.disposition is LexicalRankDisposition.RANKED:
            expected_output = RetrievalExplanationOutputCode.RANKED_INCLUDED_CANDIDATE
            expected_reason = RetrievalExplanationReasonCode.LEXICAL_RANK_PRESERVED
        else:
            expected_output = RetrievalExplanationOutputCode.EXCLUDED_CANDIDATE
            expected_reason = RetrievalExplanationReasonCode.HARD_FILTER_EXCLUSION_PRESERVED
        if self.output is not expected_output or self.reason is not expected_reason:
            raise ValueError("explanation output and reason must preserve the rank decision")
        return self


def retrieval_failure_contract(
    reason: RetrievalFailureReasonCode,
) -> tuple[RetrievalFailureCode, RetrievalTraceStageCode, str]:
    return _FAILURE_REASON_CONTRACT[reason]


class RepositoryCandidateRetrievalExplanation(BaseModel):
    """Canonical output projection over one complete retrieval trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace: RepositoryCandidateRetrievalTrace
    outcome: RetrievalTraceOutcomeCode
    stage_explanations: tuple[RetrievalTraceStageDecision, ...]
    ranked_included_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()

    @model_validator(mode="after")
    def validate_projection(self) -> RepositoryCandidateRetrievalExplanation:
        if self.outcome is not self.trace.outcome:
            raise ValueError("explanation outcome must preserve the trace outcome")
        if self.stage_explanations != self.trace.stages:
            raise ValueError("explanation stages must preserve the complete canonical trace stages")

        ranked_decisions = tuple(
            decision
            for decision in self.trace.lexical_ranking.decisions
            if decision.disposition is LexicalRankDisposition.RANKED
        )
        excluded_decisions = tuple(
            decision
            for decision in self.trace.lexical_ranking.decisions
            if decision.disposition is LexicalRankDisposition.UNRANKED
        )
        if (
            tuple(candidate.decision for candidate in self.ranked_included_candidates)
            != ranked_decisions
        ):
            raise ValueError(
                "ranked explanation outputs must preserve every included rank decision"
            )
        explained_exclusions = tuple(candidate.decision for candidate in self.excluded_candidates)
        if explained_exclusions != excluded_decisions:
            raise ValueError(
                "excluded explanation outputs must preserve every excluded rank decision"
            )
        return self
