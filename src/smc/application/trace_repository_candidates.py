"""Read-only trace construction over completed lexical retrieval decisions."""

from __future__ import annotations

from dataclasses import dataclass

from smc.domain.retrieval_candidate import LexicalCandidateGenerationResult
from smc.domain.retrieval_filter import RepositoryCandidateFilterResult
from smc.domain.retrieval_rank import RepositoryCandidateLexicalRankResult
from smc.domain.retrieval_score import RepositoryCandidateLexicalScoreResult
from smc.domain.retrieval_trace import (
    RepositoryCandidateRetrievalTrace,
    RetrievalTraceOutcomeCode,
    RetrievalTraceReasonCode,
    RetrievalTraceStageCode,
    RetrievalTraceStageDecision,
    retrieval_generation_reason,
    retrieval_trace_outcome,
)
from smc.domain.task_classification import TaskClassification


@dataclass(frozen=True)
class TraceRepositoryCandidatesRequest:
    classification: TaskClassification
    candidate_generation: LexicalCandidateGenerationResult
    hard_filtering: RepositoryCandidateFilterResult
    lexical_scoring: RepositoryCandidateLexicalScoreResult
    lexical_ranking: RepositoryCandidateLexicalRankResult


class DeterministicRepositoryCandidateRetrievalTracer:
    """Explain completed decisions without making or changing retrieval decisions."""

    def trace(
        self,
        request: TraceRepositoryCandidatesRequest,
    ) -> RepositoryCandidateRetrievalTrace:
        outcome = retrieval_trace_outcome(request.candidate_generation.outcome)
        stages = (
            RetrievalTraceStageDecision(
                stage=RetrievalTraceStageCode.TASK_CLASSIFICATION,
                outcome=RetrievalTraceOutcomeCode.COMPLETED,
                reason=RetrievalTraceReasonCode.TASK_CLASSIFICATION_PRESERVED,
            ),
            RetrievalTraceStageDecision(
                stage=RetrievalTraceStageCode.LEXICAL_CANDIDATE_GENERATION,
                outcome=outcome,
                reason=retrieval_generation_reason(request.candidate_generation.outcome),
            ),
            RetrievalTraceStageDecision(
                stage=RetrievalTraceStageCode.REPOSITORY_CANDIDATE_HARD_FILTERING,
                outcome=outcome,
                reason=RetrievalTraceReasonCode.HARD_FILTER_DECISIONS_PRESERVED,
            ),
            RetrievalTraceStageDecision(
                stage=RetrievalTraceStageCode.REPOSITORY_CANDIDATE_LEXICAL_SCORING,
                outcome=outcome,
                reason=RetrievalTraceReasonCode.LEXICAL_SCORE_DECISIONS_PRESERVED,
            ),
            RetrievalTraceStageDecision(
                stage=RetrievalTraceStageCode.REPOSITORY_CANDIDATE_LEXICAL_RANKING,
                outcome=outcome,
                reason=RetrievalTraceReasonCode.LEXICAL_RANK_DECISIONS_PRESERVED,
            ),
        )
        return RepositoryCandidateRetrievalTrace(
            outcome=outcome,
            classification=request.classification,
            candidate_generation=request.candidate_generation,
            hard_filtering=request.hard_filtering,
            lexical_scoring=request.lexical_scoring,
            lexical_ranking=request.lexical_ranking,
            stages=stages,
        )
