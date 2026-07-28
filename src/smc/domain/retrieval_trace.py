from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, model_validator

from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateGenerationResult,
)
from smc.domain.retrieval_filter import RepositoryCandidateFilterResult
from smc.domain.retrieval_rank import RepositoryCandidateLexicalRankResult
from smc.domain.retrieval_score import RepositoryCandidateLexicalScoreResult
from smc.domain.task_classification import TaskClassification


class RetrievalTraceStageCode(StrEnum):
    TASK_CLASSIFICATION = "task_classification"
    LEXICAL_CANDIDATE_GENERATION = "lexical_candidate_generation"
    REPOSITORY_CANDIDATE_HARD_FILTERING = "repository_candidate_hard_filtering"
    REPOSITORY_CANDIDATE_LEXICAL_SCORING = "repository_candidate_lexical_scoring"
    REPOSITORY_CANDIDATE_LEXICAL_RANKING = "repository_candidate_lexical_ranking"


class RetrievalTraceOutcomeCode(StrEnum):
    COMPLETED = "completed"
    MATCHES = "matches"
    EMPTY_INDEX = "empty_index"
    NO_MATCH = "no_match"


class RetrievalTraceReasonCode(StrEnum):
    TASK_CLASSIFICATION_PRESERVED = "task_classification_preserved"
    LEXICAL_MATCHES_PRESERVED = "lexical_matches_preserved"
    EMPTY_INDEX_PRESERVED = "empty_index_preserved"
    NO_MATCH_PRESERVED = "no_match_preserved"
    HARD_FILTER_DECISIONS_PRESERVED = "hard_filter_decisions_preserved"
    LEXICAL_SCORE_DECISIONS_PRESERVED = "lexical_score_decisions_preserved"
    LEXICAL_RANK_DECISIONS_PRESERVED = "lexical_rank_decisions_preserved"


_STAGE_ORDER = tuple(RetrievalTraceStageCode)
_SOURCE_OUTCOME_TO_TRACE_OUTCOME = {
    CandidateGenerationOutcome.MATCHES: RetrievalTraceOutcomeCode.MATCHES,
    CandidateGenerationOutcome.EMPTY_INDEX: RetrievalTraceOutcomeCode.EMPTY_INDEX,
    CandidateGenerationOutcome.NO_MATCH: RetrievalTraceOutcomeCode.NO_MATCH,
}
_SOURCE_OUTCOME_TO_GENERATION_REASON = {
    CandidateGenerationOutcome.MATCHES: RetrievalTraceReasonCode.LEXICAL_MATCHES_PRESERVED,
    CandidateGenerationOutcome.EMPTY_INDEX: RetrievalTraceReasonCode.EMPTY_INDEX_PRESERVED,
    CandidateGenerationOutcome.NO_MATCH: RetrievalTraceReasonCode.NO_MATCH_PRESERVED,
}
_STAGE_REASON = {
    RetrievalTraceStageCode.TASK_CLASSIFICATION: (
        RetrievalTraceReasonCode.TASK_CLASSIFICATION_PRESERVED
    ),
    RetrievalTraceStageCode.REPOSITORY_CANDIDATE_HARD_FILTERING: (
        RetrievalTraceReasonCode.HARD_FILTER_DECISIONS_PRESERVED
    ),
    RetrievalTraceStageCode.REPOSITORY_CANDIDATE_LEXICAL_SCORING: (
        RetrievalTraceReasonCode.LEXICAL_SCORE_DECISIONS_PRESERVED
    ),
    RetrievalTraceStageCode.REPOSITORY_CANDIDATE_LEXICAL_RANKING: (
        RetrievalTraceReasonCode.LEXICAL_RANK_DECISIONS_PRESERVED
    ),
}


class RetrievalTraceStageDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stage: RetrievalTraceStageCode
    outcome: RetrievalTraceOutcomeCode
    reason: RetrievalTraceReasonCode

    @model_validator(mode="after")
    def validate_stage(self) -> RetrievalTraceStageDecision:
        if self.stage is RetrievalTraceStageCode.TASK_CLASSIFICATION:
            if self.outcome is not RetrievalTraceOutcomeCode.COMPLETED:
                raise ValueError("task classification trace stage must be completed")
        elif self.outcome is RetrievalTraceOutcomeCode.COMPLETED:
            raise ValueError("retrieval decision stages require a source outcome")

        if self.stage is RetrievalTraceStageCode.LEXICAL_CANDIDATE_GENERATION:
            expected_reason = {
                RetrievalTraceOutcomeCode.MATCHES: (
                    RetrievalTraceReasonCode.LEXICAL_MATCHES_PRESERVED
                ),
                RetrievalTraceOutcomeCode.EMPTY_INDEX: (
                    RetrievalTraceReasonCode.EMPTY_INDEX_PRESERVED
                ),
                RetrievalTraceOutcomeCode.NO_MATCH: RetrievalTraceReasonCode.NO_MATCH_PRESERVED,
            }.get(self.outcome)
        else:
            expected_reason = _STAGE_REASON.get(self.stage)
        if self.reason is not expected_reason:
            raise ValueError("retrieval trace reason must agree with its stage and outcome")
        return self


class RepositoryCandidateRetrievalTrace(BaseModel):
    """Complete read-only explanation of an already decided lexical retrieval chain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: RetrievalTraceOutcomeCode
    classification: TaskClassification
    candidate_generation: LexicalCandidateGenerationResult
    hard_filtering: RepositoryCandidateFilterResult
    lexical_scoring: RepositoryCandidateLexicalScoreResult
    lexical_ranking: RepositoryCandidateLexicalRankResult
    stages: tuple[RetrievalTraceStageDecision, ...]

    @model_validator(mode="after")
    def validate_chain(self) -> RepositoryCandidateRetrievalTrace:
        source_outcome = self.candidate_generation.outcome
        expected_outcome = _SOURCE_OUTCOME_TO_TRACE_OUTCOME[source_outcome]
        if self.outcome is not expected_outcome:
            raise ValueError("retrieval trace outcome must preserve candidate generation outcome")
        if (
            self.hard_filtering.source_outcome,
            self.lexical_scoring.source_outcome,
            self.lexical_ranking.source_outcome,
        ) != (source_outcome, source_outcome, source_outcome):
            raise ValueError("retrieval trace stages must preserve one source outcome")

        generated_candidates = self.candidate_generation.candidates
        filtered_candidates = tuple(
            decision.candidate for decision in self.hard_filtering.decisions
        )
        if filtered_candidates != generated_candidates:
            raise ValueError("hard filtering must preserve every generated candidate")

        scored_filters = tuple(
            decision.filter_decision for decision in self.lexical_scoring.decisions
        )
        if scored_filters != self.hard_filtering.decisions:
            raise ValueError("lexical scoring must preserve every hard-filter decision")

        scored_by_identity = {
            decision.filter_decision.candidate.identity: decision
            for decision in self.lexical_scoring.decisions
        }
        ranked_by_identity = {
            decision.score_decision.filter_decision.candidate.identity: decision.score_decision
            for decision in self.lexical_ranking.decisions
        }
        if ranked_by_identity != scored_by_identity:
            raise ValueError("lexical ranking must preserve every lexical-score decision")

        if tuple(stage.stage for stage in self.stages) != _STAGE_ORDER:
            raise ValueError("retrieval trace stages must use canonical complete ordering")
        expected_stage_outcomes = (
            RetrievalTraceOutcomeCode.COMPLETED,
            expected_outcome,
            expected_outcome,
            expected_outcome,
            expected_outcome,
        )
        if tuple(stage.outcome for stage in self.stages) != expected_stage_outcomes:
            raise ValueError("retrieval trace stage outcomes must preserve the source outcome")
        return self


def retrieval_trace_outcome(
    source_outcome: CandidateGenerationOutcome,
) -> RetrievalTraceOutcomeCode:
    return _SOURCE_OUTCOME_TO_TRACE_OUTCOME[source_outcome]


def retrieval_generation_reason(
    source_outcome: CandidateGenerationOutcome,
) -> RetrievalTraceReasonCode:
    return _SOURCE_OUTCOME_TO_GENERATION_REASON[source_outcome]
