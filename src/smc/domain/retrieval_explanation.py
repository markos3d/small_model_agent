from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, model_validator

from smc.domain.retrieval_rank import (
    LexicalRankDisposition,
    RepositoryCandidateLexicalRankDecision,
)
from smc.domain.retrieval_trace import (
    RepositoryCandidateRetrievalTrace,
    RetrievalTraceOutcomeCode,
    RetrievalTraceStageDecision,
)


class RetrievalExplanationOutputCode(StrEnum):
    RANKED_INCLUDED_CANDIDATE = "ranked_included_candidate"
    EXCLUDED_CANDIDATE = "excluded_candidate"


class RetrievalExplanationReasonCode(StrEnum):
    LEXICAL_RANK_PRESERVED = "lexical_rank_preserved"
    HARD_FILTER_EXCLUSION_PRESERVED = "hard_filter_exclusion_preserved"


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
