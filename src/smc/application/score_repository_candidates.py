"""Deterministic lexical scoring over hard-filtered repository candidates."""

from __future__ import annotations

from smc.domain.retrieval_candidate import (
    LexicalCandidateReasonCode,
    LexicalEvidenceMatch,
)
from smc.domain.retrieval_filter import (
    CandidateFilterDisposition,
    RepositoryCandidateFilterDecision,
    RepositoryCandidateFilterResult,
)
from smc.domain.retrieval_score import (
    LexicalScore,
    LexicalScoreComponent,
    LexicalScoreComponentCode,
    LexicalScoreDisposition,
    LexicalScoreReasonCode,
    RepositoryCandidateLexicalScoreDecision,
    RepositoryCandidateLexicalScoreResult,
    lexical_score_component_sort_key,
    repository_candidate_lexical_score_decision_sort_key,
)

_COMPONENTS = {
    LexicalCandidateReasonCode.ARTIFACT_TARGET_TOKEN_MATCH: (
        LexicalScoreComponentCode.ARTIFACT_TARGET_MATCH,
        2,
    ),
    LexicalCandidateReasonCode.FEATURE_MODULE_TOKEN_MATCH: (
        LexicalScoreComponentCode.FEATURE_MODULE_MATCH,
        3,
    ),
    LexicalCandidateReasonCode.STACK_TOKEN_MATCH: (
        LexicalScoreComponentCode.STACK_MATCH,
        1,
    ),
    LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH: (
        LexicalScoreComponentCode.TASK_TEXT_MATCH,
        4,
    ),
}


class DeterministicRepositoryCandidateLexicalScorer:
    """Score included lexical evidence without ranking or restoring exclusions."""

    def score(
        self,
        filtered: RepositoryCandidateFilterResult,
    ) -> RepositoryCandidateLexicalScoreResult:
        decisions = tuple(
            sorted(
                (_score_decision(decision) for decision in filtered.decisions),
                key=repository_candidate_lexical_score_decision_sort_key,
            )
        )
        return RepositoryCandidateLexicalScoreResult(
            source_outcome=filtered.source_outcome,
            decisions=decisions,
        )


def _score_decision(
    decision: RepositoryCandidateFilterDecision,
) -> RepositoryCandidateLexicalScoreDecision:
    if decision.disposition is CandidateFilterDisposition.EXCLUDED:
        return RepositoryCandidateLexicalScoreDecision(
            filter_decision=decision,
            disposition=LexicalScoreDisposition.UNSCORED,
            reason=LexicalScoreReasonCode.HARD_FILTER_EXCLUDED,
        )

    components = tuple(
        sorted(
            (_component_for(reason.code, reason.matches) for reason in decision.candidate.reasons),
            key=lexical_score_component_sort_key,
        )
    )
    score = LexicalScore(
        total=sum(component.points for component in components),
        components=components,
    )
    return RepositoryCandidateLexicalScoreDecision(
        filter_decision=decision,
        disposition=LexicalScoreDisposition.SCORED,
        reason=LexicalScoreReasonCode.INCLUDED_CANDIDATE_SCORED,
        score=score,
    )


def _component_for(
    reason_code: LexicalCandidateReasonCode,
    matches: tuple[LexicalEvidenceMatch, ...],
) -> LexicalScoreComponent:
    component_code, unit_weight = _COMPONENTS[reason_code]
    evidence_count = sum(len(match.fields) for match in matches)
    return LexicalScoreComponent(
        code=component_code,
        source_reason=reason_code,
        matches=matches,
        unit_weight=unit_weight,
        evidence_count=evidence_count,
        points=unit_weight * evidence_count,
    )
